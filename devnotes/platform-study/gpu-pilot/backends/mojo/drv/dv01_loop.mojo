# CPU loop form of a model with one nested level (BACKEND-SPEC section 10; DV01). `model` is the policy level,
# `vmodel` the valuation item level, both generated from schedule/dv01.json. Per policy: its months (0 .. L - 1),
# capturing its quantities at each close's import month; then its items in order, each from its own start month.
# Workers as in loop_main.mojo (forked processes, shared task counter). Each policy's liability_pv per item is kept
# (the report's base and dv01 sums run over them in policy index order, whatever W); the base items' net_cf is summed
# per worker, the workers in order.
#
#   dv01_loop PACK_DIR N ROWS WORKERS REPS OUT_DIR       ROWS: policy n uses data row n mod ROWS
from std.sys import argv
from std.atomic import Atomic
from rt import *
from model import *
import vmodel as V
from io import *


def load_pack(dir: String) raises -> Dat:
    """The prepared data folder (run.sh data-prep): every input field, R = P rows."""
    return load_fields(dir)


comptime CFS = ((V.NCL * V.T + 7) // 8) * 8          # a worker's net_cf block, whole cache lines


@always_inline
def one_policy(mut st: St, mut vst: V.St, dat: Dat, n: Int, rows: Int, mut res: Array[RT, NQ],
               mut vres: Array[RT, V.NQ], imp: UnsafePointer[RT, MutUntrackedOrigin],
               lp: UnsafePointer[Float64, MutUntrackedOrigin], cf: UnsafePointer[Float64, MutUntrackedOrigin],
               ep: UnsafePointer[Int64, MutUntrackedOrigin], dummy: UnsafePointer[Int64, MutUntrackedOrigin]):
    var row = n % rows
    var L = init_policy(st, dat, row)
    for k in range(V.NCL * V.TOPNQ):
        imp[k] = RT(0)
    for t0 in range(Int(L) + DMAX):
        if t0 >= DMAX and t0 < Int(L):
            month_full(st, dat, Int64(t0), res, dummy, False)   # every cell in range (speed round)
        else:
            month_step(st, dat, Int64(t0), res, dummy, False)
        for ci in range(V.NCL):
            if Int64(t0) == V.close_m(ci) + 1:
                for q in range(NQ):
                    imp[ci * V.TOPNQ + q] = res[q]
    var err = st.err
    var cell = st.err_cell
    var lastL: Int64 = 0
    for it in range(V.NITEMS):
        V.set_item(vst, it, imp)
        var L2 = V.init_policy(vst, dat, row)
        var base = V.item_kk(it) == 0
        var ci = V.item_ci(it)
        var pv = RT(0)
        for t0 in range(Int(vst.T0), Int(L2) + V.DMAX):
            if Int64(t0) >= vst.T0 + V.DMAX and Int64(t0) < L2:
                V.month_full(vst, dat, Int64(t0), vres, dummy, False)   # every cell in range (speed round)
            else:
                V.month_step(vst, dat, Int64(t0), vres, dummy, False)
            if base and Int64(t0) < L2:
                cf[ci * V.T + t0] += Float64(vres[V.Q_NETCF])
            if Int64(t0) == L2 - 1:
                pv = vres[V.Q_PV]
        lp[(n * V.NCL + ci) * V.NCV + V.item_kk(it)] = Float64(-pv)
        if vst.err != 0:
            err |= vst.err
            if cell == 0:
                cell = vst.err_cell
        lastL = L2
    if lastL > ep[4]:
        ep[4] = lastL
    if err != 0:
        ep[0] += 1
        ep[1] |= err
        if ep[2] < 0 or Int64(n) < ep[2]:
            ep[2] = Int64(n)
            ep[3] = cell


def worker(dat: Dat, N: Int, rows: Int, task: Int, ctr: UnsafePointer[Int64, MutUntrackedOrigin],
           lp: UnsafePointer[Float64, MutUntrackedOrigin], cf: UnsafePointer[Float64, MutUntrackedOrigin],
           ep: UnsafePointer[Int64, MutUntrackedOrigin], parallel: Bool):
    var st = St()                                   # the worker's state records: allocated once, reused
    var vst = V.St()
    var res = Array[RT, NQ](fill=RT(0))
    var vres = Array[RT, V.NQ](fill=RT(0))
    var imp = shared_t[RES_T](V.NCL * V.TOPNQ)
    var dummy = shared_i64(1)
    if not parallel:
        for n in range(N):
            one_policy(st, vst, dat, n, rows, res, vres, imp, lp, cf, ep, dummy)
        return
    while True:
        var k0 = Int(Atomic[Int64].fetch_add(ctr, Int64(task)))
        if k0 >= N:
            break
        var k1 = k0 + task if k0 + task < N else N
        for n in range(k0, k1):
            one_policy(st, vst, dat, n, rows, res, vres, imp, lp, cf, ep, dummy)


def main() raises:
    var a = argv()
    var dat = load_pack(String(a[1]))
    var N = Int(String(a[2]))
    var rows = Int(String(a[3]))
    var W = Int(String(a[4]))
    var reps = Int(String(a[5]))
    var outd = String(a[6])
    var task = (N + 8 * W - 1) // (8 * W)
    task = 64 if task < 64 else (4096 if task > 4096 else task)
    var lp = shared_f64(N * V.NCL * V.NCV)
    var cfw = shared_f64(W * CFS)
    var ctr = shared_i64(8)
    var ep = shared_i64(W * 8)
    var vst = V.St()
    var runs = List[Float64]()
    var dv = List[Float64](length=V.NCL * (V.NCV - 1), fill=0.0)
    var cs = List[Float64](length=V.NCL * (V.NCV - 1), fill=0.0)
    var errs = List[Int64](length=4, fill=0)
    var bpe: Int64 = 0
    for r in range(reps + 1):
        for k in range(W * CFS):
            cfw[k] = 0.0
        for w in range(W):
            ep[8 * w] = 0
            ep[8 * w + 1] = 0
            ep[8 * w + 2] = -1
            ep[8 * w + 3] = 0
            ep[8 * w + 4] = 0
        ctr[0] = 0
        var t0 = now_s()
        if W == 1:
            worker(dat, N, rows, task, ctr, lp, cfw, ep, False)
        else:
            var pids = List[Int32]()
            for w in range(W):
                var pid = fork()
                if pid == 0:
                    pin_to(core_cpu(w, W))                  # one worker per physical core (speed round)
                    worker(dat, N, rows, task, ctr, lp, cfw + w * CFS, ep + 8 * w, True)
                    exit_child()
                pids.append(pid)
            for w in range(W):
                if wait_pid(pids[w]) != 0:
                    raise Error("worker failed")
        # the report (BACKEND-SPEC section 10)
        bpe = 0
        for w in range(W):
            bpe = ep[8 * w + 4] if ep[8 * w + 4] > bpe else bpe
        for ci in range(V.NCL):
            var m = V.close_m(ci)
            var base = 0.0
            for n in range(N):
                base += lp[(n * V.NCL + ci) * V.NCV]
            var cf = List[Float64](length=V.T, fill=0.0)
            for w in range(W):                      # worker totals in worker order
                for t in range(V.T):
                    cf[t] += cfw[w * CFS + ci * V.T + t]
            for kk in range(1, V.NCV):
                var s = 0.0
                for n in range(N):
                    s += lp[(n * V.NCL + ci) * V.NCV + kk]
                dv[ci * (V.NCV - 1) + kk - 1] = base - s
                var c = 0.0
                var nj = Int(bpe - m - 1)
                for j in range(nj if nj > 0 else 0):
                    c += cf[Int(m) + 1 + j] * (V.mkt_price(vst, dat, m + 1, V.curve_k(kk), m + Int64(j) + 2) -
                                                 V.mkt_price(vst, dat, m + 1, -1, m + Int64(j) + 2))  # one route
                cs[ci * (V.NCV - 1) + kk - 1] = c
        runs.append(now_s() - t0)
        errs[0] = 0
        errs[1] = 0
        errs[2] = -1
        errs[3] = 0
        for w in range(W):
            errs[0] += ep[8 * w]
            errs[1] |= ep[8 * w + 1]
            if ep[8 * w + 2] >= 0 and (errs[2] < 0 or ep[8 * w + 2] < errs[2]):
                errs[2] = ep[8 * w + 2]
                errs[3] = ep[8 * w + 3]
    write_file(outd + "/liability_pv.bin", lp.bitcast[UInt8](), N * V.NCL * V.NCV * 8)
    write_file(outd + "/dv01.bin", dv.unsafe_ptr().bitcast[UInt8](), V.NCL * (V.NCV - 1) * 8)
    write_file(outd + "/cs01.bin", cs.unsafe_ptr().bitcast[UInt8](), V.NCL * (V.NCV - 1) * 8)
    print("RESULT {" + result_fields(runs, N, errs[0], errs[1], errs[2], errs[3]) + ", \"task\": " + String(task) + ", \"placement\": \"" + pin_note(W) + "\"" +
          ", \"book_projection_end\": " + String(bpe) + "}")
