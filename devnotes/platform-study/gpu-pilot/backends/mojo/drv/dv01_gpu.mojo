# GPU form of a model with one nested level (BACKEND-SPEC section 10; DV01), the prescribed mapping:
#   1. policy kernel: one thread per policy runs the policy level (its months) and writes its captured imports
#      (the policy quantities at each close's import month) to device memory;
#   2. item kernel: one thread per (item, policy), item-major (thread = item x C + policy, C a multiple of 128, so a
#      block holds one item for 128 consecutive policies). A block steps through the item's months together; for a
#      base item it reduces net_cf per month (warp tree 16..1, the 4 warps in order) into partials[block][month];
#      at the end it reduces liability_pv the same way into a per-block partial. Per-thread values, captured
#      imports, the warp tree and the warp-order adds in the build's precision (RT: float32 in the f32 build,
#      -D RED64 float64); each block's sum converted to float64 once. Each thread writes its policy's
#      liability_pv (and the item's horizon) for the report's index-order sums;
#   3. reduce kernel: per item, liability_pv over the blocks in order; per close, the base item's net_cf per month
#      over the blocks in order (float64), added into the totals.
# The report on the host: dv01 from the per-policy liability_pv in index order (as the CPU loop: bit-equal), and the
# GPU's own dv01 from the device sums (dv01_device.bin); cs01 from the reduced cash flows and mkt_price.
#
#   dv01_gpu ptx FILE
#   dv01_gpu run|emu PACK_DIR N ROWS REPS OUT_DIR
from std.sys import argv, stderr
from std.memory import stack_allocation, AddressSpace
from max.gpu import thread_idx, block_idx, block_dim, barrier, lane_id
from max.gpu.primitives.warp import shuffle_down
from max.gpu.host import DeviceContext, get_gpu_target
from max.gpu.host.compile import _compile_code
from rt import *
from model import *
import vmodel as V
from io import *

comptime BLOCK = 128
comptime WARPS = 4
comptime PF64 = UnsafePointer[Float64, MutUntrackedOrigin]
comptime PF32 = UnsafePointer[Float32, MutUntrackedOrigin]
comptime PI64 = UnsafePointer[Int64, MutUntrackedOrigin]
comptime PRT = UnsafePointer[RT, MutUntrackedOrigin]     # captured imports: the build's precision (5a)
comptime NIMP = V.NCL * V.TOPNQ


# ------------------------------------------------------------------------------------------------ per-thread code
@always_inline
def policy_thread(mut st: St, dat: Dat, n: Int, imp: PRT, dummy: PI64) -> Int64:
    """The policy level of policy n; its quantities at each close's import month into imp[n][close][q]."""
    var res = Array[RT, NQ](fill=RT(0))
    var L = init_policy(st, dat, n)
    var o = imp + n * NIMP
    for k in range(NIMP):
        o[k] = RT(0)
    for t0 in range(Int(L) + DMAX):
        month_step(st, dat, Int64(t0), res, dummy, False)
        for ci in range(V.NCL):
            if Int64(t0) == V.close_m(ci) + 1:
                for q in range(NQ):
                    o[ci * V.TOPNQ + q] = res[q]
    return L


@always_inline
def warp_tree[dt: DType](v0: Scalar[dt]) -> Scalar[dt]:
    var v = v0
    v += shuffle_down(v, 16)
    v += shuffle_down(v, 8)
    v += shuffle_down(v, 4)
    v += shuffle_down(v, 2)
    v += shuffle_down(v, 1)
    return v


def policy_kernel(dd: PF64, ds: PF32, di: PI64, R: Int64, n0: Int64, count: Int64, imp: PRT, errs: PI64, orig: PI64):
    var i = Int(block_idx.x) * BLOCK + Int(thread_idx.x)
    if Int64(i) >= count:
        return
    var n = Int(n0) + i
    var dat = Dat(dd, ds, di, Int(R))
    var st = St()
    _ = policy_thread(st, dat, n, imp, errs)
    var o = Int(orig[n])                             # device row n -> book policy o (book_order)
    errs[2 * o] = st.err
    errs[2 * o + 1] = st.err_cell


def item_kernel(dd: PF64, ds: PF32, di: PI64, R: Int64, n0: Int64, count: Int64, C: Int64, imp: PRT,
                lp: PF64, proj: PI64, plp: PF64, pcf: PF64, ierr: PI64, orig: PI64):
    """Thread = item x C + i, policy n = n0 + i. plp[item][block of the item]; pcf[close][block][month]."""
    var tid = Int(thread_idx.x)
    var lane = tid & 31
    var warp = tid >> 5
    var g = Int(block_idx.x) * BLOCK + tid
    var it = g // Int(C)
    var i = g - it * Int(C)
    var bi = i // BLOCK                              # the block's index within its item
    var nbi = Int(C) // BLOCK
    var n = Int(n0) + i
    var inb = Int64(i) < count
    var dat = Dat(dd, ds, di, Int(R))
    var vst = V.St()
    var vres = Array[RT, V.NQ](fill=RT(0))
    var L: Int64 = 0
    if inb:
        V.set_item(vst, it, imp + n * NIMP)
        L = V.init_policy(vst, dat, n)
    var shL = stack_allocation[WARPS, Int64, address_space=AddressSpace.SHARED]()
    var sh = stack_allocation[WARPS, RT, address_space=AddressSpace.SHARED]()
    var Lw = L
    var x = shuffle_down(Lw, 16)
    Lw = x if x > Lw else Lw
    x = shuffle_down(Lw, 8)
    Lw = x if x > Lw else Lw
    x = shuffle_down(Lw, 4)
    Lw = x if x > Lw else Lw
    x = shuffle_down(Lw, 2)
    Lw = x if x > Lw else Lw
    x = shuffle_down(Lw, 1)
    Lw = x if x > Lw else Lw
    if lane == 0:
        shL[warp] = Lw
    var base = V.item_kk(it) == 0
    var ci = V.item_ci(it)
    var cfb = pcf + (ci * nbi + bi) * V.T
    if base:
        for k in range(tid, V.T, BLOCK):
            cfb[k] = 0.0
    barrier()
    var Lmax: Int64 = 0
    for w in range(WARPS):
        Lmax = shL[w] if shL[w] > Lmax else Lmax
    var T0 = Int(V.close_m(ci)) + 1                  # the item's start month (the same for the whole block)
    var pv = RT(0)
    for t0 in range(T0, Int(Lmax) + V.DMAX):
        var live = inb and Int64(t0) < L + V.DMAX
        if live:
            V.month_step(vst, dat, Int64(t0), vres, ierr, False)
            if Int64(t0) == L - 1:
                pv = vres[V.Q_PV]
        if base:                                     # uniform across the block
            var v = vres[V.Q_NETCF] if (live and Int64(t0) >= vst.T0 and Int64(t0) < L) else RT(0)
            v = warp_tree(v)
            if lane == 0:
                sh[warp] = v
            barrier()
            if tid == 0 and t0 < V.T:                 # the block's slot holds V.T months: no write past it
                var acc = RT(0)
                for w in range(WARPS):
                    acc += sh[w]
                cfb[t0] = Float64(acc)
            barrier()
    var lv = -pv if inb else RT(0)
    if inb:
        var o = Int(orig[n])                         # per-policy outputs at the book policy index
        lp[(o * V.NCL + ci) * V.NCV + V.item_kk(it)] = Float64(lv)
        proj[o * V.NITEMS + it] = L
        if vst.err != 0:
            ierr[2 * (o * V.NITEMS + it)] = vst.err
            ierr[2 * (o * V.NITEMS + it) + 1] = vst.err_cell
    var v = warp_tree(lv)
    barrier()
    if lane == 0:
        sh[warp] = v
    barrier()
    if tid == 0:
        var acc = RT(0)
        for w in range(WARPS):
            acc += sh[w]
        plp[it * nbi + bi] = Float64(acc)


def reduce_kernel(plp: PF64, pcf: PF64, nb: Int64, nbi: Int64, tlp: PF64, tcf: PF64):
    """k < NITEMS: liability_pv of item k over its blocks; else (close, month): the base net_cf over the blocks."""
    var k = Int(block_idx.x) * Int(block_dim.x) + Int(thread_idx.x)
    if k < V.NITEMS:
        var acc = 0.0
        for b in range(Int(nb)):
            acc += plp[k * Int(nbi) + b]
        tlp[k] += acc
        return
    var j = k - V.NITEMS
    if j >= V.NCL * V.T:
        return
    var c = j // V.T
    var t = j - c * V.T
    var acc = 0.0
    for b in range(Int(nb)):
        acc += pcf[(c * Int(nbi) + b) * V.T + t]
    tcf[j] += acc


# ------------------------------------------------------------------------------------------------ CPU execution
def emu_chunk(dat: Dat, n0: Int, count: Int, C: Int, imp: PRT, lp: PF64, proj: PI64, plp: PF64, pcf: PF64,
              errs: PI64, ierr: PI64, mut st: St, mut vsts: List[V.St], orig: PI64):
    """policy_kernel and item_kernel for a chunk, on the CPU: the same per-thread code, the same reductions."""
    for i in range(count):
        _ = policy_thread(st, dat, n0 + i, imp, errs)
        var o = Int(orig[n0 + i])
        errs[2 * o] = st.err
        errs[2 * o + 1] = st.err_cell
    var nbi = C // BLOCK
    var Ls = List[Int64](length=BLOCK, fill=0)
    var pvs = List[RT](length=BLOCK, fill=RT(0))
    var vals = List[RT](length=BLOCK, fill=RT(0))
    var vres = Array[RT, V.NQ](fill=RT(0))
    for it in range(V.NITEMS):
        var ci = V.item_ci(it)
        var base = V.item_kk(it) == 0
        var T0 = Int(V.close_m(ci)) + 1
        for bi in range(nbi):
            var Lmax: Int64 = 0
            for tid in range(BLOCK):
                var i = bi * BLOCK + tid
                Ls[tid] = 0
                pvs[tid] = RT(0)
                if i < count:
                    V.set_item(vsts[tid], it, imp + (n0 + i) * NIMP)
                    Ls[tid] = V.init_policy(vsts[tid], dat, n0 + i)
                Lmax = Ls[tid] if Ls[tid] > Lmax else Lmax
            var cfb = pcf + (ci * nbi + bi) * V.T
            if base:
                for k in range(V.T):
                    cfb[k] = 0.0
            for t0 in range(T0, Int(Lmax) + V.DMAX):
                for tid in range(BLOCK):
                    var i = bi * BLOCK + tid
                    var live = i < count and Int64(t0) < Ls[tid] + V.DMAX
                    vals[tid] = RT(0)
                    if live:
                        V.month_step(vsts[tid], dat, Int64(t0), vres, ierr, False)
                        if Int64(t0) == Ls[tid] - 1:
                            pvs[tid] = vres[V.Q_PV]
                        if Int64(t0) >= vsts[tid].T0 and Int64(t0) < Ls[tid]:
                            vals[tid] = vres[V.Q_NETCF]
                if base and t0 < V.T:
                    cfb[t0] = Float64(block_sum(vals))
            for tid in range(BLOCK):
                var i = bi * BLOCK + tid
                vals[tid] = RT(0)
                if i < count:
                    var n = Int(orig[n0 + i])              # the book policy of device row n0 + i
                    vals[tid] = -pvs[tid]
                    lp[(n * V.NCL + ci) * V.NCV + V.item_kk(it)] = Float64(-pvs[tid])
                    proj[n * V.NITEMS + it] = Ls[tid]
                    if vsts[tid].err != 0:
                        ierr[2 * (n * V.NITEMS + it)] = vsts[tid].err
                        ierr[2 * (n * V.NITEMS + it) + 1] = vsts[tid].err_cell
            plp[it * nbi + bi] = Float64(block_sum(vals))


def block_sum[dt: DType](vals: List[Scalar[dt]]) -> Scalar[dt]:
    """The kernel's reduction of 128 values: per warp the shuffle tree (a lane past 31 reads its own value), then the
    4 warp sums in warp order from 0.0."""
    var lanes = List[Scalar[dt]](length=32, fill=Scalar[dt](0))
    var nxt = List[Scalar[dt]](length=32, fill=Scalar[dt](0))
    var acc = Scalar[dt](0)
    for w in range(WARPS):
        for l in range(32):
            lanes[l] = vals[w * 32 + l]
        var off = 16
        while off > 0:
            for l in range(32):
                nxt[l] = lanes[l] + (lanes[l + off] if l + off < 32 else lanes[l])
            for l in range(32):
                lanes[l] = nxt[l]
            off //= 2
        acc += lanes[0]
    return acc


def emu_reduce(plp: PF64, pcf: PF64, nb: Int, nbi: Int, tlp: PF64, tcf: PF64):
    for k in range(V.NITEMS):
        var acc = 0.0
        for b in range(nb):
            acc += plp[k * nbi + b]
        tlp[k] += acc
    for j in range(V.NCL * V.T):
        var c = j // V.T
        var t = j - c * V.T
        var acc = 0.0
        for b in range(nb):
            acc += pcf[(c * nbi + b) * V.T + t]
        tcf[j] += acc


# ------------------------------------------------------------------------------------------------ host
# ------------------------------------------------------------------------------------------------ book order
def book_order(src: Dat, N: Int, rows: Int) -> PI64:
    """The device order of the book (owner's correction 66aa99f7: summation order is free): policies sorted by
    projection horizon L, longest first (a stable counting sort), so the lanes of a warp finish together. L of book
    policy n is that of shipped row n mod rows (init_policy on the host, before the timer). PILOT_GPU_SORT=0: the
    book order. Returns ordp[device row] = book policy index."""
    from std.os import getenv
    var ordp = shared_i64(N + 1)
    if getenv("PILOT_GPU_SORT") == "0":
        for n in range(N):
            ordp[n] = Int64(n)
        return ordp
    var Lr = List[Int](length=rows, fill=0)
    var Lmax = 0
    for r in range(rows):
        var st = St()
        var L = Int(init_policy(st, src, r))
        L = 0 if L < 0 else L
        Lr[r] = L
        Lmax = L if L > Lmax else Lmax
    var start = List[Int](length=Lmax + 2, fill=0)
    for n in range(N):
        start[Lr[n % rows]] += 1
    var pos = 0
    for L in range(Lmax, -1, -1):
        var c = start[L]
        start[L] = pos
        pos += c
    for n in range(N):
        var L = Lr[n % rows]
        ordp[start[L]] = Int64(n)
        start[L] += 1
    return ordp


def load_book(dir: String, N: Int, rows: Int, mut ordp: PI64) raises -> Dat:
    """Book policy n = shipped row n mod rows, materialised in the device order (book_order)."""
    var src = load_fields(dir)
    ordp = book_order(src, N, rows)
    var sd = src.d
    var ss = src.s
    var si = src.i
    var d = shared_f64(size_d(N) + 1)
    var s = shared_f32(size_s(N) + 1)
    var i = shared_i64(size_i(N) + 1)
    materialise_d(sd, d, N, rows, ordp)
    materialise_s(ss, s, N, rows, ordp)
    materialise_i(si, i, N, rows, ordp)
    return Dat(d, s, i, N)


def report(dat: Dat, N: Int, lp: PF64, proj: PI64, tlp: PF64, tcf: PF64, outd: String) raises:
    """dv01 from the per-policy liability_pv in index order (dv01.bin, as the CPU loop) and from the device sums
    (dv01_device.bin); cs01 from the reduced base cash flows and mkt_price (cs01.bin)."""
    var vst = V.St()
    var bpe: Int64 = 0
    for n in range(N):
        var L = proj[n * V.NITEMS + V.NITEMS - 1]
        bpe = L if L > bpe else bpe
    var NK = V.NCV - 1
    var dv = List[Float64](length=V.NCL * NK, fill=0.0)
    var dg = List[Float64](length=V.NCL * NK, fill=0.0)
    var cs = List[Float64](length=V.NCL * NK, fill=0.0)
    for ci in range(V.NCL):
        var m = V.close_m(ci)
        var base = 0.0
        for n in range(N):
            base += lp[(n * V.NCL + ci) * V.NCV]
        var gbase = 0.0
        var gshock = List[Float64](length=V.NCV, fill=0.0)
        for it in range(V.NITEMS):
            if V.item_ci(it) == ci:
                gshock[V.item_kk(it)] = tlp[it]
        gbase = gshock[0]
        for kk in range(1, V.NCV):
            var s = 0.0
            for n in range(N):
                s += lp[(n * V.NCL + ci) * V.NCV + kk]
            dv[ci * NK + kk - 1] = base - s
            dg[ci * NK + kk - 1] = gbase - gshock[kk]
            var c = 0.0
            var nj = Int(bpe - m - 1)
            for j in range(nj if nj > 0 else 0):
                c += tcf[ci * V.T + Int(m) + 1 + j] * (V.mkt_price(vst, dat, m + 1, V.curve_k(kk), m + Int64(j) + 2) -
                                                 V.mkt_price(vst, dat, m + 1, -1, m + Int64(j) + 2))  # one route
            cs[ci * NK + kk - 1] = c
    write_file(outd + "/liability_pv.bin", lp.bitcast[UInt8](), N * V.NCL * V.NCV * 8)
    write_file(outd + "/dv01.bin", dv.unsafe_ptr().bitcast[UInt8](), V.NCL * NK * 8)
    write_file(outd + "/dv01_device.bin", dg.unsafe_ptr().bitcast[UInt8](), V.NCL * NK * 8)
    write_file(outd + "/cs01.bin", cs.unsafe_ptr().bitcast[UInt8](), V.NCL * NK * 8)


def err_fields(errs: PI64, ierr: PI64, N: Int) -> List[Int64]:
    var cnt: Int64 = 0
    var fl: Int64 = 0
    var first: Int64 = -1
    var cell: Int64 = 0
    for n in range(N):
        var e = errs[2 * n]
        var c = errs[2 * n + 1]
        for it in range(V.NITEMS):
            e |= ierr[2 * (n * V.NITEMS + it)]
            if c == 0:
                c = ierr[2 * (n * V.NITEMS + it) + 1]
        if e != 0:
            cnt += 1
            fl |= e
            if first < 0:
                first = Int64(n)
                cell = c
    return [cnt, fl, first, cell]


def ptx(path: String) raises:
    var f = open(path, "w")
    f.write(String(_compile_code[policy_kernel, target=get_gpu_target["sm_86"]()]().asm))
    f.write("\n")
    f.write(String(_compile_code[item_kernel, target=get_gpu_target["sm_86"]()]().asm))
    f.write("\n")
    f.write(String(_compile_code[reduce_kernel, target=get_gpu_target["sm_86"]()]().asm))
    f.close()


def emu(dir: String, N: Int, rows: Int, reps: Int, outd: String) raises:
    var ordp = shared_i64(1)                         # replaced by load_book
    var dat = load_book(dir, N, rows, ordp)
    var C = ((N + BLOCK - 1) // BLOCK) * BLOCK
    C = C if C < 8192 else 8192
    var nbi = C // BLOCK
    var imp = shared_t[RES_T](N * NIMP)
    var lp = shared_f64(N * V.NCL * V.NCV)
    var proj = shared_i64(N * V.NITEMS)
    var errs = shared_i64(2 * N)
    var ierr = shared_i64(2 * N * V.NITEMS)
    var plp = shared_f64(V.NITEMS * nbi)
    var pcf = shared_f64(V.NCL * nbi * V.T)
    var tlp = shared_f64(V.NITEMS)
    var tcf = shared_f64(V.NCL * V.T)
    var st = St()
    var vsts = List[V.St]()
    for _ in range(BLOCK):
        vsts.append(V.St())
    var runs = List[Float64]()
    var launches = 0
    for r in range(reps + 1):
        var t0 = now_s()
        for k in range(V.NITEMS):
            tlp[k] = 0.0
        for k in range(V.NCL * V.T):
            tcf[k] = 0.0
        for k in range(2 * N * V.NITEMS):
            ierr[k] = 0
        launches = 0
        var n0 = 0
        while n0 < N:
            var cnt = C if n0 + C <= N else N - n0
            emu_chunk(dat, n0, cnt, C, imp, lp, proj, plp, pcf, errs, ierr, st, vsts, ordp)
            emu_reduce(plp, pcf, (cnt + BLOCK - 1) // BLOCK, nbi, tlp, tcf)
            launches += 3
            n0 += cnt
        report(dat, N, lp, proj, tlp, tcf, outd)
        runs.append(now_s() - t0)
    var e = err_fields(errs, ierr, N)
    print("RESULT {" + result_fields(runs, N, e[0], e[1], e[2], e[3]) + ", \"chunk\": " + String(C) +
          ", \"launches\": " + String(launches) + "}")


def gpu(dir: String, N: Int, rows: Int, reps: Int, outd: String) raises:
    var ordp = shared_i64(1)                         # replaced by load_book
    var dat = load_book(dir, N, rows, ordp)
    var ctx = DeviceContext()
    var dev = ctx.name()
    var th = now_s()
    var bd = ctx.enqueue_create_buffer[DType.float64](size_d(N) + 1)
    var bs = ctx.enqueue_create_buffer[DType.float32](size_s(N) + 1)
    var bi = ctx.enqueue_create_buffer[DType.int64](size_i(N) + 1)
    ctx.enqueue_copy(bd, dat.d)
    ctx.enqueue_copy(bs, dat.s)
    ctx.enqueue_copy(bi, dat.i)
    var borig = ctx.enqueue_create_buffer[DType.int64](N + 1)    # device row -> book policy (book_order)
    ctx.enqueue_copy(borig, ordp)
    ctx.synchronize()
    var h2d = now_s() - th
    var peak = (size_d(N) + 1) * 8 + (size_s(N) + 1) * 4 + (size_i(N) + 1) * 8 + (N + 1) * 8
    # a chunk of C policies = C x NITEMS item threads; C a multiple of 128 in [128, 65,536], chosen by timing a first
    # chunk of 1,024 policies (rule 6, alignment round R5); buffers sized for the largest C
    var CMAX = 65536
    var Cfull = ((N + BLOCK - 1) // BLOCK) * BLOCK
    var nbimax = (CMAX if Cfull > CMAX else Cfull) // BLOCK
    var imp = ctx.enqueue_create_buffer[RES_T](N * NIMP)
    var lp = ctx.enqueue_create_buffer[DType.float64](N * V.NCL * V.NCV)
    var proj = ctx.enqueue_create_buffer[DType.int64](N * V.NITEMS)
    var errs = ctx.enqueue_create_buffer[DType.int64](2 * N)
    var ierr = ctx.enqueue_create_buffer[DType.int64](2 * N * V.NITEMS)
    var plp = ctx.enqueue_create_buffer[DType.float64](V.NITEMS * nbimax)
    var pcf = ctx.enqueue_create_buffer[DType.float64](V.NCL * nbimax * V.T)
    var tlp = ctx.enqueue_create_buffer[DType.float64](V.NITEMS)
    var tcf = ctx.enqueue_create_buffer[DType.float64](V.NCL * V.T)
    peak += N * NIMP * (8 if RES_T == DType.float64 else 4) + N * V.NCL * V.NCV * 8 + N * V.NITEMS * 8 + 2 * N * 8 + 2 * N * V.NITEMS * 8
    peak += V.NITEMS * nbimax * 8 + V.NCL * nbimax * V.T * 8 + V.NITEMS * 8 + V.NCL * V.T * 8
    var z1 = List[Float64](length=V.NITEMS, fill=0.0)
    var z2 = List[Float64](length=V.NCL * V.T, fill=0.0)
    var z3 = List[Int64](length=2 * N * V.NITEMS, fill=0)
    var nred = V.NITEMS + V.NCL * V.T
    # compile_s (R4): the kernels' PTX (made by mojo build) to loaded modules (driver JIT, module load), no launch
    var tc = now_s()
    var fp = ctx.compile_function[policy_kernel]()
    var fi = ctx.compile_function[item_kernel]()
    var fr = ctx.compile_function[reduce_kernel]()
    ctx.synchronize()
    var compile_s = now_s() - tc
    # chunk size (R5): time one chunk of c0 = min(1,024, N rounded up to 128) policies, all three kernels, and scale
    # to about 0.25 s per chunk; C a multiple of 128, clamped to [128, 65,536]
    var c0 = 1024 if Cfull > 1024 else Cfull
    var n0c = c0 if c0 < N else N
    var nb0 = c0 // BLOCK
    var tk = now_s()
    ctx.enqueue_function(fp, bd, bs, bi, Int64(N), Int64(0), Int64(n0c), imp, errs, borig, grid_dim=nb0, block_dim=BLOCK)
    ctx.enqueue_function(fi, bd, bs, bi, Int64(N), Int64(0), Int64(n0c), Int64(c0), imp, lp, proj, plp, pcf, ierr,
                         borig, grid_dim=V.NITEMS * nb0, block_dim=BLOCK)
    ctx.enqueue_function(fr, plp, pcf, Int64(nb0), Int64(nb0), tlp, tcf, grid_dim=(nred + 127) // 128, block_dim=128)
    ctx.synchronize()
    var dtc = now_s() - tk
    var cc = Int(Float64(c0) * 0.25 / (dtc if dtc > 1e-9 else 1e-9))
    cc = (cc // BLOCK) * BLOCK
    var C = 128 if cc < 128 else (CMAX if cc > CMAX else cc)
    C = C if C < Cfull else Cfull
    var runs = List[Float64]()
    var launches = 0
    for r in range(reps + 1):
        ctx.enqueue_copy(tlp, z1.unsafe_ptr())
        ctx.enqueue_copy(tcf, z2.unsafe_ptr())
        ctx.enqueue_copy(ierr, z3.unsafe_ptr())
        ctx.synchronize()
        var t0 = now_s()
        launches = 0
        var n0 = 0
        while n0 < N:
            var cnt = C if n0 + C <= N else N - n0
            var nb = (cnt + BLOCK - 1) // BLOCK
            ctx.enqueue_function(fp, bd, bs, bi, Int64(N), Int64(n0), Int64(cnt), imp, errs, borig, grid_dim=nb,
                                 block_dim=BLOCK)
            ctx.enqueue_function(fi, bd, bs, bi, Int64(N), Int64(n0), Int64(cnt), Int64(nb * BLOCK), imp, lp,
                                 proj, plp, pcf, ierr, borig, grid_dim=V.NITEMS * nb, block_dim=BLOCK)
            ctx.enqueue_function(fr, plp, pcf, Int64(nb), Int64(nb), tlp, tcf,
                                 grid_dim=(nred + 127) // 128, block_dim=128)
            launches += 3
            n0 += cnt
        ctx.synchronize()
        runs.append(now_s() - t0)
    var hlp = List[Float64](length=N * V.NCL * V.NCV, fill=0.0)
    var hproj = List[Int64](length=N * V.NITEMS, fill=0)
    var htlp = List[Float64](length=V.NITEMS, fill=0.0)
    var htcf = List[Float64](length=V.NCL * V.T, fill=0.0)
    var td = now_s()
    ctx.enqueue_copy(hlp.unsafe_ptr(), lp)
    ctx.enqueue_copy(hproj.unsafe_ptr(), proj)
    ctx.enqueue_copy(htlp.unsafe_ptr(), tlp)
    ctx.enqueue_copy(htcf.unsafe_ptr(), tcf)
    ctx.synchronize()
    var d2h = now_s() - td
    var herr = List[Int64](length=2 * N, fill=0)
    var hierr = List[Int64](length=2 * N * V.NITEMS, fill=0)
    ctx.enqueue_copy(herr.unsafe_ptr(), errs)
    ctx.enqueue_copy(hierr.unsafe_ptr(), ierr)
    ctx.synchronize()
    var P1 = hlp.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin]()
    var P2 = hproj.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin]()
    var P3 = htlp.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin]()
    var P4 = htcf.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin]()
    var trep = now_s()
    report(dat, N, P1, P2, P3, P4, outd)
    var report_s = now_s() - trep
    var e = err_fields(herr.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin](),
                       hierr.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin](), N)
    # laptop fix 4: P1..P4 and the pointers above carry no origin, so Mojo's ASAP destruction freed these host
    # lists right after their unsafe_ptr() calls and report() / err_fields() read (and wrote) freed memory: on the
    # RTX 3070, liability_pv[0] came out as a heap pointer (4.4e-310) on the shipped book and liability_pv.bin as
    # zeros on twins1050. The lists now live until here.
    _ = hlp^
    _ = hproj^
    _ = htlp^
    _ = htcf^
    _ = herr^
    _ = hierr^
    print("RESULT {" + result_fields(runs, N, e[0], e[1], e[2], e[3]) + ", \"device\": \"" + dev +
          "\", \"compile_s\": " + fstr(compile_s) + ", \"h2d_s\": " + fstr(h2d) + ", \"d2h_s\": " + fstr(d2h) +
          ", \"transfer_s\": " + fstr(h2d + d2h) + ", \"report_s\": " + fstr(report_s) +
          ", \"calib_chunk\": " + String(c0) + ", \"calib_s\": " + fstr(dtc) +
          ", \"peak_device_mb\": " + fstr(Float64(peak) / 1048576.0) + ", \"chunk\": " + String(C) +
          ", \"launches\": " + String(launches) + "}")


def main() raises:
    var a = argv()
    var mode = String(a[1])
    if mode == "ptx":
        ptx(String(a[2]))
        return
    var dir = String(a[2])
    var N = Int(String(a[3]))
    var rows = Int(String(a[4]))
    var reps = Int(String(a[5]))
    if mode == "emu":
        emu(dir, N, rows, reps, String(a[6]))
    else:
        gpu(dir, N, rows, reps, String(a[6]))
