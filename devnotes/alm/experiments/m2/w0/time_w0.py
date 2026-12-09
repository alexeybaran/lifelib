"""W0 run timings on the compiled base model (one process per call; run it under quiet-run).

usage: python time_w0.py N FEED [--tag TAG]
N: opening instruments (100, 1000, 5000); FEED: cap | sec7 | sec14 (the liabilities).  Environment: W0_THREADS=k fills the opening table in k threads before the first
run (default 0: the first run values lazily, as N1/N3 timed it); W0_BUILD, ALM_NATIVE.

One process: the path item Path[0] (set-up, its parts named; untimed for the runs), then
  liability   Path[0].liab_res(): the liability model's collect (once per path)
  link_path   Path[0].liab_pv(), pay_vec(), target0(): the collected sums into the array
  first       Run[0, 0.0]: item (its book; the path item's values copied, the link's array
              read) + months 0 .. 599 (one compiled value(599) call)
  repeat      Run[0, b0] (b0 = the path's amount: the same run, a new item)
-> results/time.jsonl (one line)
"""
import json
import os
import resource
import sys
import time
from pathlib import Path

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import w0env  # noqa: E402

HERE = w0env.HERE
BUILD = Path(os.environ.get('W0_BUILD', '/root/alm_build/m2/w0/b_O3'))
_pc = time.perf_counter


def main(n, feed, tag):
    sys.setrecursionlimit(100000)
    load = os.getloadavg()
    import w0alm
    import w0path
    kr = w0path.kernel()
    sys.path.insert(0, str(BUILD / 'cy'))
    import W0_nomx_cy
    m = W0_nomx_cy.mx_model
    inputs = {0: dict(mode='simple', n=n, liab=feed)}
    w0alm.attach(m, inputs)
    a = _pc()
    P = m.Path[0]
    setup_s = _pc() - a
    nth = int(os.environ.get('W0_THREADS', '0'))
    a = _pc()
    fill = w0path.fill(P.tb, nth) if nth > 0 else 0
    fill_s = _pc() - a
    a = _pc()
    P.liab_res()
    b = _pc()
    P.liab_pv()
    P.pay_vec()
    b0 = float(P.target0())
    c = _pc()
    rec = dict(n=n, feed=feed, tag=tag, loadavg_start=load, affinity=sorted(os.sched_getaffinity(0)),
               plain=kr.plain(), build=str(BUILD), native=os.environ.get('ALM_NATIVE'),
               setup_s=setup_s, setup_parts=dict(inputs[0]['parts']), nthreads=nth,
               fill_rows=fill, fill_s=fill_s, liability_s=b - a, link_path_s=c - b)
    runs = []
    for r, bb in ((0, 0.0), (1, b0)):     # the first run, then the same run as a new item
        c0 = time.process_time()
        a = _pc()
        s = m.Run[0, bb]
        b = _pc()
        v = s.value(599)
        d = _pc()
        runs.append(dict(run='first' if r == 0 else 'repeat', b=bb, item_s=b - a, months_s=d - b,
                         wall_s=d - a, cpu_s=time.process_time() - c0, end_value=float(v),
                         parts=s.bk.parts(), n_valued=P.tb.n_valued, t_val=P.tb.t_val))
    rec['runs'] = runs
    rec['maxrss_mb'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    with open(HERE / 'results' / 'time.jsonl', 'a') as f:
        f.write(json.dumps(rec, default=float) + '\n')
    print(json.dumps(dict(n=n, feed=feed, tag=tag, setup=round(setup_s, 4),
                          liability=round(rec['liability_s'], 4),
                          first=round(runs[0]['wall_s'], 4),
                          repeat=[round(x['wall_s'], 4) for x in runs[1:]])))


if __name__ == '__main__':
    a = sys.argv[1:]
    main(int(a[0]), a[1], a[a.index('--tag') + 1] if '--tag' in a else '')
