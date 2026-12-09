import time
_T_ENTRY = time.time()
_P_ENTRY = time.perf_counter()
"""W0 batch: N valuation paths in ONE process on the compiled base model (feeds W14).

usage: python batch_w0.py N NTH [--tag TAG] [--save]
N paths (1, 4, 16): path 0 is run 0's captured path (capture), paths 1 and 2 the captured paths
capture_p1 and capture_p2 (their own books, pools and liabilities), paths 3.. STAND-INS: path 0's
book and liabilities with its zero curves shifted in parallel (``w0path.shifted``; FX, cash
rates and fixings path 0's) -- not real stress scenarios, labelled so.  NTH: the opening fill's
threads (``kreal.fill_open`` releases the GIL; the run Cells hold it, so runs and trials are
serial).  BATCH_MODE=seq (default): path by path -- item, fill in NTH threads, runs; pipe: every
path item first, each path's fill (one thread) handed to a pool of NTH threads as its item is made,
then each path's runs once its fill is done (runs of one path overlap fills of the others).

Per path, in order: the path item Path[p] (its book item Book[k] made first and timed apart when
the path is the book's first), the opening fill, the liability link (liab_pv, target0), a simple
run Run[p, 0.0] (months 0..599, one compiled value(599)), and a Bermuda BEL solve -- f10's
``funding_solve`` as solve_w0.py (xtol max(1, 1e-9 b0), probe_min 1e-9 b0, max 8 trials, verify
1e-3), each trial a new item Run[p, b].  A run item is read and then released (``del
m.Run[p, b]``: its book freed) unless BATCH_KEEP=1 keeps every item.  Seconds and resident memory (``/proc/self/statm``, the
current RSS, not the peak) are taken around each part.
-> results/batch.jsonl (one line per process with --save)
"""
import json  # noqa: E402
import os  # noqa: E402
import resource  # noqa: E402
import sys  # noqa: E402
from concurrent.futures import ThreadPoolExecutor  # noqa: E402
from pathlib import Path  # noqa: E402

_pc = time.perf_counter
PP = {}
a = _pc()
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import w0env  # noqa: E402
import numpy as np  # noqa: E402
PP['import_core'] = _pc() - a
HERE = w0env.HERE
BUILD = Path(os.environ.get('W0_BUILD', '/root/alm_build/m2/w0/b_O3'))
CAPS = {0: None, 1: '/root/alm_build/m2/capture_p1', 2: '/root/alm_build/m2/capture_p2'}
MODE = os.environ.get('BATCH_MODE', 'seq')         # seq | pipe
KEEP = os.environ.get('BATCH_KEEP', '0') == '1'   # 1: keep every run item (no release)
SHIFTS = (100, -100, 50, -50, 25, -25, 200, -200, 10, -10, 150, -150, 75)
F10_X = 545879.0668731803
_PAGE = os.sysconf('SC_PAGE_SIZE')


def rss():
    with open('/proc/self/statm') as f:
        return int(f.read().split()[1]) * _PAGE


def plan(n):
    """(inputs, books) for n paths."""
    books, inputs = {}, {}
    for p in range(n):
        k = p if p < 3 else 0
        if k not in books:
            books[k] = dict(capture=CAPS[k], run=0, n=5000, T=600)
        e = dict(mode='simple', book=k, liab='cap')
        if p >= 3:
            e['scen'] = dict(shift_bp=SHIFTS[p - 3])
        inputs[p] = e
    return inputs, books


def main(n, nth, tag, save):
    sys.setrecursionlimit(100000)
    load = os.getloadavg()
    a = _pc()
    import modelx  # noqa: F401
    PP['import_modelx'] = _pc() - a
    a = _pc()
    sys.path.insert(0, str(HERE.parent / 'p1' / 'f3'))
    import trials as T3
    F = T3._fws()
    PP['import_solver'] = _pc() - a
    a = _pc()
    import w0alm
    import w0path
    from solve_w0 import summarise
    kr = w0path.kernel()
    kr.set_plain(int(os.environ.get('W0_PLAIN', '0')))
    from nkern import kbook
    PP['kernel'] = _pc() - a
    a = _pc()
    sys.path.insert(0, str(BUILD / 'cy'))
    import W0_nomx_cy
    m = W0_nomx_cy.mx_model
    PP['compiled_model'] = _pc() - a
    inputs, books = plan(n)
    F10_HIST = [json.loads(x) for x in (HERE.parent / 'p1' / 'f8' / 'results' / 'simple_seq.jsonl')
                .read_text().splitlines()][-1]['result']['history']
    w0alm.attach(m, inputs, books)
    rss0 = rss()
    c0 = time.process_time()
    T0 = _pc()
    brec, prec = {}, []
    pool = ThreadPoolExecutor(max(nth, 1)) if MODE == 'pipe' else None
    fut = {}

    def item(p):
        e = inputs[p]
        k = e['book']
        r = dict(p=p, book=k, scenario=('captured ' + (CAPS[k] or '/root/alm_build/m2/capture'))
                 if 'scen' not in e else f'stand-in: path 0 zero curves {SHIFTS[p - 3]:+d} bp')
        if k not in brec:                    # the book item, made once, shared
            r0, a = rss(), _pc()
            bd = m.Book[k].shared
            brec[k] = dict(seconds=_pc() - a, rss_delta=rss() - r0, parts=dict(bd.parts),
                           open_path=books[k]['parts'].get('open_path'), bytes=bd.bytes(),
                           nrow=bd.nrow, first_path=p)
        r0, a = rss(), _pc()
        P = m.Path[p]
        r['path_item_s'] = _pc() - a
        r['path_rss'] = rss() - r0
        r['path_parts'] = {x: v for x, v in e['parts'].items()}
        r['path_mem'] = dict(e.get('mem', {}))
        r['table_bytes'] = P.tb.table_bytes()
        if MODE == 'pipe' and nth > 0:        # the fill in a pool thread (GIL released)
            fut[p] = pool.submit(w0path.fill, P.tb, 1)
        return r

    def runs(p, r):
        e = inputs[p]
        P = m.Path[p]
        tb = P.tb
        r0, a = rss(), _pc()
        if MODE == 'pipe':
            r['fill_rows'] = fut[p].result() if nth > 0 else 0
            r['fill_wait_s'] = _pc() - a
            r['fill_kernel_s'] = tb.fill_s
        else:
            r['fill_rows'] = w0path.fill(tb, nth) if nth > 0 else 0
            r['fill_kernel_s'] = tb.fill_s
        r['fill_s'] = _pc() - a
        r['fill_rss'] = rss() - r0
        a = _pc()
        b0 = float(P.liab_pv())
        P.target0()
        r['liab_s'] = _pc() - a
        r['b0'] = b0
        r0, a = rss(), _pc()
        s = m.Run[p, 0.0]
        v = s.value(599)
        r['simple_s'] = _pc() - a
        r['simple_rss'] = rss() - r0
        r['simple_end_value'] = float(v)
        r['simple_book_bytes'] = s.bk.nbytes()
        if not KEEP:                          # read, then release the run item and its book
            del s
            del m.Run[p, 0.0]
        recs = []

        def trial(b):
            t0 = _pc()
            s = m.Run[p, float(b)]
            v599 = s.value(599)
            cbc = [(s.cash(0, t), s.cash(1, t)) for t in range(600)]
            crep = [s.cash_rep(t) for t in range(600)]
            sm = summarise(e['path_obj'], b, cbc, crep, v599, kbook.dot2)
            recs.append(dict(b=float(b), wall_s=_pc() - t0, book_bytes=s.bk.nbytes(),
                             feasible=sm['feasible'], digest=sm['digest']))
            if not KEEP:
                del s
                del m.Run[p, float(b)]
            return F.TrialSummary(**sm)
        btol = 1e-9 * b0
        r0, a = rss(), _pc()
        res = F.funding_solve(trial, b0, xtol=max(1.0, btol), probe_min=btol, max_trials=8,
                              verify=(1e-3,))
        r['solve_s'] = _pc() - a
        r['solve_rss'] = rss() - r0
        d = res.as_dict()
        r.update(x=d['x'], status=d['status'], n_trials=d['trials'], trials=recs,
                 n_valued=tb.n_valued, t_val=tb.t_val)
        if p == 0:
            r['x_minus_f10'] = d['x'] - F10_X
            r['digests_equal_f10'] = [h[4] == g[4] and h[0] == g[0]
                                      for h, g in zip(d['history'], F10_HIST)]
        r['history'] = d['history']
        r['rss_end'] = rss()
        r['wall_s'] = r['path_item_s'] + r['fill_s'] + r['liab_s'] + r['simple_s'] + r['solve_s']
        prec.append(r)
        print(json.dumps(dict(p=p, scen=r['scenario'][-40:], item=round(r['path_item_s'], 3),
                              fill=round(r['fill_s'], 3), simple=round(r['simple_s'], 4),
                              solve=round(r['solve_s'], 3), x=r['x'], status=r['status'],
                              trials=r['n_trials'], rss_mb=round(rss() / 2**20))), flush=True)

    if MODE == 'pipe':                        # every path item first (fills start), then runs
        rs = [item(p) for p in range(n)]
        t_items = _pc() - T0
        for p in range(n):
            runs(p, rs[p])
        pool.shutdown()
    else:                                     # path by path: item, fill (nth threads), runs
        t_items = None
        for p in range(n):
            runs(p, item(p))
    total = _pc() - T0
    out = dict(n=n, nthreads=nth, mode=MODE, items_phase_s=t_items, tag=tag, keep_items=KEEP, loadavg_start=load, loadavg_end=os.getloadavg(),
               affinity=sorted(os.sched_getaffinity(0)), plain=kr.plain(), build=str(BUILD),
               native=os.environ.get('ALM_NATIVE'), process_parts=dict(PP),
               before_paths_s=T0 - _P_ENTRY, rss_before_paths=rss0,
               rss_end=rss(), maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               total_paths_s=total, cpu_paths_s=time.process_time() - c0,
               books={str(k): v for k, v in brec.items()}, paths=prec)
    if save:
        with open(os.environ.get('BATCH_OUT', HERE / 'results' / 'batch.jsonl'), 'a') as f:
            f.write(json.dumps(out, default=float) + '\n')
    print(json.dumps(dict(n=n, nthreads=nth, mode=MODE, tag=tag, total=round(total, 3),
                          books_s=round(sum(v['seconds'] for v in brec.values()), 3),
                          rss_mb=round(rss() / 2**20))))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(int(a[0]), int(a[1]), a[a.index('--tag') + 1] if '--tag' in a else '', '--save' in a)
