# GPU form driver (BACKEND-TASK section 3), model-independent: the generated module `model` gives St, init_policy,
# month_step and the layout. One GPU thread per policy, the whole month loop inside the kernel; blocks of 128
# threads step through the months together; per month and quantity a warp-shuffle tree (16, 8, 4, 2, 1), then the
# 4 warp sums in warp order, into partials[block][q][tq]: in the
# build's precision (RT: float32 in the f32 build, -D RED64 float64), the block's sum converted to float64 once (float64); a second kernel adds a chunk's partials over the
# blocks, in block order, into the totals (float64). The book's data rows are materialised (row n = shipped row
# n mod P) and uploaded once.
#
#   gpu_main ptx FILE                                    PTX of both kernels for sm_86 (no device needed)
#   gpu_main run PACK_DIR N REPS shipped|totals OUT DISC  on the GPU
#   gpu_main emu PACK_DIR N REPS shipped|totals OUT DISC  the same per-thread code on the CPU, through the same
#                                                        blocks of 128, shuffle tree, warp order and block order
from std.sys import argv
from std.memory import stack_allocation, AddressSpace
from max.gpu import thread_idx, block_idx, block_dim, barrier, lane_id
from max.gpu.primitives.warp import shuffle_down
from max.gpu.host import DeviceContext, get_gpu_target
from max.gpu.host.compile import _compile_code
from rt import *
from model import *
from io import *

comptime BLOCK = 128
comptime WARPS = 4
comptime PF64 = UnsafePointer[Float64, MutUntrackedOrigin]
comptime PF32 = UnsafePointer[Float32, MutUntrackedOrigin]
comptime PI64 = UnsafePointer[Int64, MutUntrackedOrigin]


def pilot_kernel(dd: PF64, ds: PF32, di: PI64, R: Int64, n0: Int64, count: Int64, part: PF64, perpol: PF64,
                 disc: PI64, want: Int64, errs: PI64):
    var tid = Int(thread_idx.x)
    var lane = tid & 31
    var warp = tid >> 5
    var i = Int(block_idx.x) * BLOCK + tid
    var n = Int(n0) + i
    var dat = Dat(dd, ds, di, Int(R))
    var st = St()
    var L: Int64 = 0
    var inb = Int64(i) < count
    if inb:
        L = init_policy(st, dat, n)
    var shL = stack_allocation[WARPS, Int64, address_space=AddressSpace.SHARED]()
    var sh = stack_allocation[NQ * WARPS, RT, address_space=AddressSpace.SHARED]()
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
    var pb = part + Int(block_idx.x) * NQ * T
    for k in range(tid, NQ * T, BLOCK):
        pb[k] = 0.0
    barrier()
    var Lmax: Int64 = 0
    for w in range(WARPS):
        Lmax = shL[w] if shL[w] > Lmax else Lmax
    var res = Array[RT, NQ](fill=RT(0))
    var wantd = want != 0 and inb
    var dptr = disc + (i * K * T if wantd else 0)
    for t0 in range(Int(Lmax) + DMAX):
        var live = inb and t0 < Int(L) + DMAX
        if live:
            month_step(st, dat, Int64(t0), res, dptr, wantd)
        comptime for q in range(NQ):
            var tq = t0 - q_delay(q)
            var ok = live and tq >= 0 and tq < Int(L)
            var v = res[q] if ok else RT(0)
            if wantd and ok:
                perpol[(i * NQ + q) * T + tq] = Float64(v)
            v += shuffle_down(v, 16)
            v += shuffle_down(v, 8)
            v += shuffle_down(v, 4)
            v += shuffle_down(v, 2)
            v += shuffle_down(v, 1)
            if lane == 0:
                sh[q * WARPS + warp] = v
        barrier()
        if tid < NQ:
            var tq = t0 - q_delay(tid)
            if tq >= 0 and tq < T:
                var acc = RT(0)
                for w in range(WARPS):
                    acc += sh[tid * WARPS + w]
                pb[tid * T + tq] = Float64(acc)             # once per block, quantity and month
        barrier()
    if inb:
        errs[2 * n] = st.err
        errs[2 * n + 1] = st.err_cell


def pilot_reduce(part: PF64, nblocks: Int64, tot: PF64):
    var k = Int(block_idx.x) * Int(block_dim.x) + Int(thread_idx.x)
    if k >= NQ * T:
        return
    var acc = 0.0
    for b in range(Int(nblocks)):
        acc += part[b * NQ * T + k]
    tot[k] += acc


# ------------------------------------------------------------------------------------------------ CPU execution
def emu_chunk(dat: Dat, n0: Int, count: Int, part: PF64, perpol: PF64, disc: PI64, want: Bool, errs: PI64,
              mut states: List[St], vals: PF64):
    """pilot_kernel for every block of the chunk, on the CPU: the same per-thread code; the same reduction."""
    var nblocks = (count + BLOCK - 1) // BLOCK
    var Ls = List[Int64](length=BLOCK, fill=0)
    var res = Array[RT, NQ](fill=RT(0))
    var lanes = List[RT](length=32, fill=RT(0))
    var nxt = List[RT](length=32, fill=RT(0))
    var ws = List[RT](length=WARPS, fill=RT(0))
    for b in range(nblocks):
        var Lmax: Int64 = 0
        for tid in range(BLOCK):
            var i = b * BLOCK + tid
            Ls[tid] = 0
            if i < count:
                Ls[tid] = init_policy(states[tid], dat, n0 + i)
            Lmax = Ls[tid] if Ls[tid] > Lmax else Lmax
        var pb = part + b * NQ * T
        for k in range(NQ * T):
            pb[k] = 0.0
        for t0 in range(Int(Lmax) + DMAX):
            for tid in range(BLOCK):
                var i = b * BLOCK + tid
                var inb = i < count
                var live = inb and t0 < Int(Ls[tid]) + DMAX
                var wantd = want and inb
                if live:
                    month_step(states[tid], dat, Int64(t0), res, disc + (i * K * T if wantd else 0), wantd)
                for q in range(NQ):
                    var tq = t0 - q_delay(q)
                    var ok = live and tq >= 0 and tq < Int(Ls[tid])
                    var v = res[q] if ok else RT(0)
                    if wantd and ok:
                        perpol[(i * NQ + q) * T + tq] = Float64(v)
                    vals[tid * NQ + q] = Float64(v)         # exact; read back as RT below
            for q in range(NQ):
                for w in range(WARPS):
                    for l in range(32):
                        lanes[l] = RT(vals[(w * 32 + l) * NQ + q])
                    var off = 16
                    while off > 0:                  # __shfl_down_sync: a lane past 31 reads its own value
                        for l in range(32):
                            nxt[l] = lanes[l] + (lanes[l + off] if l + off < 32 else lanes[l])
                        for l in range(32):
                            lanes[l] = nxt[l]
                        off //= 2
                    ws[w] = lanes[0]
                var tq = t0 - q_delay(q)
                if tq >= 0 and tq < T:
                    var acc = RT(0)
                    for w in range(WARPS):
                        acc += ws[w]
                    pb[q * T + tq] = Float64(acc)
        for tid in range(BLOCK):
            var i = b * BLOCK + tid
            if i < count:
                errs[2 * (n0 + i)] = states[tid].err
                errs[2 * (n0 + i) + 1] = states[tid].err_cell


def emu_reduce(part: PF64, nblocks: Int, tot: PF64):
    for k in range(NQ * T):
        var acc = 0.0
        for b in range(nblocks):
            acc += part[b * NQ * T + k]
        tot[k] += acc


# ------------------------------------------------------------------------------------------------ host
def load_book(dir: String, N: Int) raises -> Dat:
    """The shipped rows from the adapter's pack files, materialised to N rows (row n = shipped row n mod P)."""
    var src = load_fields(dir)
    var sd = src.d
    var ss = src.s
    var si = src.i
    var d = shared_f64(size_d(N) + 1)
    var s = shared_f32(size_s(N) + 1)
    var i = shared_i64(size_i(N) + 1)
    materialise_d(sd, d, N)
    materialise_s(ss, s, N)
    materialise_i(si, i, N)
    return Dat(d, s, i, N)


def err_summary(errs: PI64, N: Int) -> List[Int64]:
    var cnt: Int64 = 0
    var fl: Int64 = 0
    var first: Int64 = -1
    var cell: Int64 = 0
    for n in range(N):
        var e = errs[2 * n]
        if e != 0:
            cnt += 1
            fl |= e
            if first < 0:
                first = Int64(n)
                cell = errs[2 * n + 1]
    return [cnt, fl, first, cell]


def runs_json(runs: List[Float64], N: Int, e: List[Int64]) -> String:
    return result_fields(runs, N, e[0], e[1], e[2], e[3])


def ptx(path: String) raises:
    var a = _compile_code[pilot_kernel, target=get_gpu_target["sm_86"]()]().asm
    var b = _compile_code[pilot_reduce, target=get_gpu_target["sm_86"]()]().asm
    var f = open(path, "w")
    f.write(String(a))
    f.write("\n")
    f.write(String(b))
    f.close()


def emu(dir: String, N: Int, reps: Int, shipped: Bool, outf: String, discf: String) raises:
    var dat = load_book(dir, N)
    var C = ((N + BLOCK - 1) // BLOCK) * BLOCK if shipped else 8192
    var nbmax = (C + BLOCK - 1) // BLOCK
    var part = shared_f64(nbmax * NQ * T)
    var tot = shared_f64(NQ * T)
    var errs = shared_i64(2 * N)
    var perpol = shared_f64(N * NQ * T if shipped else 1)
    var disc = shared_i64(N * K * T if shipped else 1)
    var vals = shared_f64(BLOCK * NQ)
    var states = List[St]()
    for _ in range(BLOCK):
        states.append(St())
    var runs = List[Float64]()
    var launches = 0
    for r in range(reps + 1):
        var t0 = now_s()
        for k in range(NQ * T):
            tot[k] = 0.0
        launches = 0
        var n0 = 0
        while n0 < N:
            var cnt = C if n0 + C <= N else N - n0
            emu_chunk(dat, n0, cnt, part, perpol + n0 * NQ * T, disc + n0 * K * T, shipped, errs, states, vals)
            emu_reduce(part, (cnt + BLOCK - 1) // BLOCK, tot)
            launches += 2
            n0 += cnt
        runs.append(now_s() - t0)
    if shipped:
        write_file(outf, perpol.bitcast[UInt8](), N * NQ * T * 8)
        write_file(discf, disc.bitcast[UInt8](), N * K * T * 8)
    else:
        write_file(outf, tot.bitcast[UInt8](), NQ * T * 8)
    print("RESULT {" + runs_json(runs, N, err_summary(errs, N)) + ", \"chunk\": " + String(C) + ", \"launches\": " +
          String(launches) + "}")


def gpu(dir: String, N: Int, reps: Int, shipped: Bool, outf: String, discf: String) raises:
    var dat = load_book(dir, N)
    var ctx = DeviceContext()
    var dev = ctx.name()
    var peak = 0
    var th = now_s()
    var bd = ctx.enqueue_create_buffer[DType.float64](size_d(N) + 1)
    var bs = ctx.enqueue_create_buffer[DType.float32](size_s(N) + 1)
    var bi = ctx.enqueue_create_buffer[DType.int64](size_i(N) + 1)
    peak += (size_d(N) + 1) * 8 + (size_s(N) + 1) * 4 + (size_i(N) + 1) * 8
    ctx.enqueue_copy(bd, dat.d)
    ctx.enqueue_copy(bs, dat.s)
    ctx.enqueue_copy(bi, dat.i)
    ctx.synchronize()
    var h2d = now_s() - th
    var CMAX = 262144
    var Cs = ((N + BLOCK - 1) // BLOCK) * BLOCK
    var nbmax = ((Cs if shipped else CMAX) + BLOCK - 1) // BLOCK
    var part = ctx.enqueue_create_buffer[DType.float64](nbmax * NQ * T)
    var tot = ctx.enqueue_create_buffer[DType.float64](NQ * T)
    var errs = ctx.enqueue_create_buffer[DType.int64](2 * N)
    var perpol = ctx.enqueue_create_buffer[DType.float64](N * NQ * T if shipped else 1)
    var disc = ctx.enqueue_create_buffer[DType.int64](N * K * T if shipped else 1)
    peak += nbmax * NQ * T * 8 + NQ * T * 8 + 2 * N * 8 + (N * NQ * T * 8 + N * K * T * 8 if shipped else 16)
    var zero = List[Float64](length=NQ * T, fill=0.0)
    var want: Int64 = 1 if shipped else 0
    # first launch (module load, PTX JIT): measured apart
    var tc = now_s()
    ctx.enqueue_function[pilot_kernel](bd, bs, bi, Int64(N), Int64(0), Int64(0), part, perpol, disc, want, errs,
                                       grid_dim=1, block_dim=BLOCK)
    ctx.enqueue_function[pilot_reduce](part, Int64(0), tot, grid_dim=1, block_dim=128)
    ctx.synchronize()
    var compile_s = now_s() - tc
    var C = Cs
    if not shipped:
        var c0 = 8192 if N > 8192 else ((N + BLOCK - 1) // BLOCK) * BLOCK
        var tk = now_s()
        ctx.enqueue_function[pilot_kernel](bd, bs, bi, Int64(N), Int64(0), Int64(c0 if c0 < N else N), part, perpol,
                                           disc, want, errs, grid_dim=(c0 + BLOCK - 1) // BLOCK, block_dim=BLOCK)
        ctx.synchronize()
        var dt = now_s() - tk
        var c = Int(Float64(c0) * 0.25 / (dt if dt > 1e-9 else 1e-9))
        c = (c // BLOCK) * BLOCK
        C = 1024 if c < 1024 else (CMAX if c > CMAX else c)
    var runs = List[Float64]()
    var launches = 0
    for r in range(reps + 1):
        ctx.enqueue_copy(tot, zero.unsafe_ptr())
        ctx.synchronize()
        var t0 = now_s()
        launches = 0
        var n0 = 0
        while n0 < N:
            var cnt = C if n0 + C <= N else N - n0
            var nb = (cnt + BLOCK - 1) // BLOCK
            ctx.enqueue_function[pilot_kernel](bd, bs, bi, Int64(N), Int64(n0), Int64(cnt), part, perpol, disc, want,
                                               errs, grid_dim=nb, block_dim=BLOCK)
            ctx.enqueue_function[pilot_reduce](part, Int64(nb), tot, grid_dim=(NQ * T + 127) // 128, block_dim=128)
            launches += 2
            n0 += cnt
        ctx.synchronize()
        runs.append(now_s() - t0)
    var host_tot = List[Float64](length=NQ * T, fill=0.0)
    var td = now_s()
    ctx.enqueue_copy(host_tot.unsafe_ptr(), tot)
    var host_pp = List[Float64](length=N * NQ * T if shipped else 1, fill=0.0)
    var host_disc = List[Int64](length=N * K * T if shipped else 1, fill=0)
    if shipped:
        ctx.enqueue_copy(host_pp.unsafe_ptr(), perpol)
        ctx.enqueue_copy(host_disc.unsafe_ptr(), disc)
    ctx.synchronize()
    var d2h = now_s() - td
    var host_err = List[Int64](length=2 * N, fill=0)
    ctx.enqueue_copy(host_err.unsafe_ptr(), errs)
    ctx.synchronize()
    if shipped:
        write_file(outf, host_pp.unsafe_ptr().bitcast[UInt8](), N * NQ * T * 8)
        write_file(discf, host_disc.unsafe_ptr().bitcast[UInt8](), N * K * T * 8)
    else:
        write_file(outf, host_tot.unsafe_ptr().bitcast[UInt8](), NQ * T * 8)
    var ep = host_err.unsafe_ptr().unsafe_origin_cast[MutUntrackedOrigin]()
    print("RESULT {" + runs_json(runs, N, err_summary(ep, N)) + ", \"device\": \"" + dev + "\", \"compile_s\": " + fstr(compile_s) +
          ", \"h2d_s\": " + fstr(h2d) + ", \"d2h_s\": " + fstr(d2h) + ", \"peak_device_mb\": " +
          fstr(Float64(peak) / 1048576.0) + ", \"chunk\": " + String(C) + ", \"launches\": " + String(launches) + "}")


def main() raises:
    var a = argv()
    var mode = String(a[1])
    if mode == "ptx":
        ptx(String(a[2]))
        return
    var dir = String(a[2])
    var N = Int(String(a[3]))
    var reps = Int(String(a[4]))
    var shipped = String(a[5]) == "shipped"
    if mode == "emu":
        emu(dir, N, reps, shipped, String(a[6]), String(a[7]))
    else:
        gpu(dir, N, reps, shipped, String(a[6]), String(a[7]))
