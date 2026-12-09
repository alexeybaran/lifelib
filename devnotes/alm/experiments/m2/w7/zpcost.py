"""Candidate 2: item creation with and without zero pages, on W6's forms C and K+ rebuilt by W7
(``zp_build.sh``).  One process per call:

usage: python zpcost.py FORM BUILD N        (W6's environment, nenv; compiled model from BUILD)
  item     median / min / max of 11 new items (m.Run[b], no Cell evaluated), after a warm-up
           item, the items kept alive (as W6's itemcost.py)
  rss      VmRSS growth per kept item (MB)
  run      first run (item + value(599)) and 4 repeats (new items), each bit-equal to W6's
           contract (b) reference: value and cash_rep of every month
-> one JSON line appended to results/zpcost.jsonl
"""
import json
import os
import pickle
import statistics as stt
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'w6'), str(HERE)]


def rss():
    for ln in open('/proc/self/status'):
        if ln.startswith('VmRSS'):
            return int(ln.split()[1]) / 1024.0


def main(form, build, n):
    os.environ['W6_BUILD'] = build
    import nenv  # noqa: F401
    import numpy as np
    import check
    import w6alm
    sys.setrecursionlimit(100000)
    la = open('/proc/loadavg').read().split()[:3]
    m, refs, tb = check.load(form, 'cy', n)
    w6alm.fill(tb, 1)
    R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    rv = np.array([R['months'][t]['value'] for t in range(600)])
    rc = np.array([R['months'][t]['cash_rep'] for t in range(600)])
    b0 = refs['ratio'] * refs['liab0']
    runs, eq = [], []
    for i, b in enumerate((0.0, b0, b0 + 2.0, b0 + 3.0, b0 + 4.0)):   # first run, then repeats
        a = time.perf_counter()
        s = m.Run[b]
        s.value(599)
        runs.append(time.perf_counter() - a)
        if i < 2:
            v = np.array([s.value(t) for t in range(600)])
            c = np.array([s.cash_rep(t) for t in range(600)])
            eq.append(bool(np.array_equal(v, rv) and np.array_equal(c, rc)))
    m.Run[1.0]
    xs, r0 = [], rss()
    for i in range(11):
        a = time.perf_counter()
        m.Run[2.0 + i]
        xs.append(time.perf_counter() - a)
    r1 = rss()
    rec = dict(form=form, build=build, n=n, loadavg=la, cpus=sorted(os.sched_getaffinity(0)),
               item=dict(median=stt.median(xs), min=min(xs), max=max(xs)),
               rss_per_item_mb=(r1 - r0) / 11, run_first=runs[0], run_repeat=runs[1],
               run_more=runs[2:], equal_first_repeat=eq)
    with open(HERE / 'results' / 'zpcost.jsonl', 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print(json.dumps(rec))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]))
