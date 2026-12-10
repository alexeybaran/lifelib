# CPU loop form driver (BACKEND-TASK section 2), model-independent: the generated module `model` gives St,
# init_policy, month_step and the layout. Workers are forked processes sharing mmap memory; policies are handed out
# in tasks of clamp(ceil(N / (8 W)), 64, 4096) consecutive policies from a shared counter (atomic fetch-add); each
# worker keeps its own float64 totals [NQ][T], added in worker order at the end. W = 1: a plain loop, no counter, no
# fork. A shipped-book run also writes the per-policy results and the discrete cells.
#
#   loop_main PACK_DIR N WORKERS REPS shipped|totals OUT_FILE [DISC_FILE]
from std.sys import argv
from std.atomic import Atomic
from rt import *
from model import *
from io import *


def load_pack(dir: String) raises -> Dat:
    """The prepared data folder (run.sh data-prep): every input field, R = P rows."""
    return load_fields(dir)


@always_inline
def one_policy(mut st: St, dat: Dat, n: Int, mut res: Array[RT, NQ],
               tot: UnsafePointer[Float64, MutUntrackedOrigin], shipped: Bool,
               pp: UnsafePointer[Float64, MutUntrackedOrigin], dp: UnsafePointer[Int64, MutUntrackedOrigin],
               ep: UnsafePointer[Int64, MutUntrackedOrigin]):
    var L = init_policy(st, dat, n % P)
    var dptr = dp + n * K * T if shipped else dp
    for t0 in range(Int(L) + DMAX):
        if t0 >= DMAX and t0 < Int(L):
            # every cell and quantity in range (0 <= delay <= DMAX): the guard-free month and unchecked totals
            # (speed round, bulletin 3 items 1 and 2); same cells, same order, same values
            month_full(st, dat, Int64(t0), res, dptr, shipped)
            comptime for q in range(NQ):
                var tq = t0 - q_delay(q)
                tot[q * T + tq] += Float64(res[q])
                if shipped:
                    pp[(n * NQ + q) * T + tq] = Float64(res[q])
            continue
        month_step(st, dat, Int64(t0), res, dptr, shipped)
        comptime for q in range(NQ):
            var tq = t0 - q_delay(q)
            if tq >= 0 and tq < Int(L):
                tot[q * T + tq] += Float64(res[q])
                if shipped:
                    pp[(n * NQ + q) * T + tq] = Float64(res[q])
    if st.err != 0:
        ep[0] += 1
        ep[1] |= st.err
        if ep[2] < 0 or Int64(n) < ep[2]:
            ep[2] = Int64(n)
            ep[3] = st.err_cell


def worker(dat: Dat, N: Int, task: Int, ctr: UnsafePointer[Int64, MutUntrackedOrigin], tot: UnsafePointer[Float64, MutUntrackedOrigin],
           shipped: Bool, pp: UnsafePointer[Float64, MutUntrackedOrigin], dp: UnsafePointer[Int64, MutUntrackedOrigin],
           ep: UnsafePointer[Int64, MutUntrackedOrigin], parallel: Bool):
    var st = St()                                   # the worker's state record: allocated once, reused
    var res = Array[RT, NQ](fill=RT(0))
    if not parallel:
        for n in range(N):
            one_policy(st, dat, n, res, tot, shipped, pp, dp, ep)
        return
    while True:
        var k0 = Int(Atomic[Int64].fetch_add(ctr, Int64(task)))
        if k0 >= N:
            break
        var k1 = k0 + task if k0 + task < N else N
        for n in range(k0, k1):
            one_policy(st, dat, n, res, tot, shipped, pp, dp, ep)


def main() raises:
    var a = argv()
    var dat = load_pack(String(a[1]))
    var N = Int(String(a[2]))
    var W = Int(String(a[3]))
    var reps = Int(String(a[4]))
    var shipped = String(a[5]) == "shipped"
    var outf = String(a[6])
    var task = (N + 8 * W - 1) // (8 * W)
    task = 64 if task < 64 else (4096 if task > 4096 else task)
    # per-worker blocks padded to whole 64-byte cache lines (mmap is page-aligned): no false sharing between
    # workers' totals or error slots; each worker's state record and rings are in its own (forked) process
    var TS = ((NQ * T + 7) // 8) * 8
    var tot = shared_f64(W * TS)
    var ctr = shared_i64(8)
    var ep = shared_i64(W * 8)
    var pp = shared_f64(N * NQ * T if shipped else 1)
    var dp = shared_i64(N * K * T if shipped else 1)
    var runs = List[Float64]()
    var final = List[Float64](length=NQ * T, fill=0.0)
    var errs = List[Int64](length=4, fill=0)
    for r in range(reps + 1):
        for k in range(W * TS):
            tot[k] = 0.0
        for w in range(W):
            ep[8 * w] = 0
            ep[8 * w + 1] = 0
            ep[8 * w + 2] = -1
            ep[8 * w + 3] = 0
        ctr[0] = 0
        var t0 = now_s()
        if W == 1:
            worker(dat, N, task, ctr, tot, shipped, pp, dp, ep, False)
        else:
            var pids = List[Int32]()
            for w in range(W):
                var pid = fork()
                if pid == 0:
                    pin_to(core_cpu(w, W))                  # one worker per physical core (speed round)
                    worker(dat, N, task, ctr, tot + w * TS, shipped, pp, dp, ep + 8 * w, True)
                    exit_child()
                pids.append(pid)
            for w in range(W):
                if wait_pid(pids[w]) != 0:
                    raise Error("worker failed")
        for k in range(NQ * T):                     # worker totals added in worker order
            var s = 0.0
            for w in range(W):
                s += tot[w * TS + k]
            final[k] = s
        var dt = now_s() - t0
        runs.append(dt)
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
    if shipped:
        write_file(outf, pp.bitcast[UInt8](), N * NQ * T * 8)
        write_file(String(a[7]), dp.bitcast[UInt8](), N * K * T * 8)
    else:
        write_file(outf, final.unsafe_ptr().bitcast[UInt8](), NQ * T * 8)
    print("RESULT {" + result_fields(runs, N, errs[0], errs[1], errs[2], errs[3]) + ", \"task\": " + String(task) + ", \"placement\": \"" + pin_note(W) + "\"" + "}")
