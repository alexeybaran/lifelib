"""Cost of per-instrument detail on request (form K+), with forms K and C's reads of the same
numbers for comparison.  One process: path set-up, model load, fill (untimed here; wrun.py times
those), then
  run_a       item A = Run[0.0]: the run (cy: value(599); live / ex: months in order)
  month300    on A, every instrument held after month 300 (the reference's list): units(i, 300),
              the trade, the value and (K+) receipt(i, k, 300) for each currency
  run_b       item B = Run[ratio * liab0] (a new item, the same amount): the run
  all_months  on B, every instrument held after month t, for t = 0 .. 599: the same reads
K+: units, trade, value_d, receipt (formula Cells; checked against the kernel row units_k for the
month-300 set); K: units, trade_i, value_i (kernel reads); C: units, trade, value_i (Cells
already evaluated by the run, except value_i).
usage: python kpcost.py FORM KIND N      -> one line appended to results/kpcost.jsonl
"""
import json
import pickle
import sys
import time
from pathlib import Path

import nenv  # noqa: F401
import numpy as np
import check
import w6alm

HERE = Path(__file__).resolve().parent
_pc = time.perf_counter


def rss():
    for ln in open('/proc/self/status'):
        if ln.startswith('VmRSS'):
            return int(ln.split()[1]) * 1024


def reads(form, s, t, held, C=2):
    if form == 'KP':
        for i in held:
            s.units(i, t)
            s.trade(i, t)
            s.value_d(i, t)
            for k in range(C):
                s.receipt(i, k, t)
        return 3 + C
    if form == 'K':
        for i in held:
            s.units(i, t)
            s.trade_i(i, t)
            s.value_i(i, t)
        return 3
    for i in held:
        s.units(i, t)
        s.trade(i, t)
        s.value_i(i, t)
    return 3


def run(s, kind):
    if kind == 'cy':
        s.value(599)
    else:
        for t in range(600):
            s.value(t)


def main():
    form, kind, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    sys.setrecursionlimit(1000000)
    R = pickle.load(open(f'/root/alm_build/m2/w6/refb_{n}.pkl', 'rb'))
    m, refs, tb = check.load(form, kind, n)
    w6alm.fill(tb, 1)
    out = dict(form=form, kind=kind, n=n, time=time.time(), loadavg=open('/proc/loadavg').read().split()[:3])
    r0 = rss()
    a = _pc(); s = m.Run[0.0]; run(s, kind); out['run_a_s'] = _pc() - a
    r1 = rss()
    held = R['months'][300]['held']
    a = _pc(); per = reads(form, s, 300, held); out['month300_s'] = _pc() - a
    r2 = rss()
    out['month300_reads'] = per * len(held)
    if form == 'KP':
        out['month300_units_equal_kernel'] = all(s.units(i, 300) == s.units_k(i, 300) for i in held)
    out['month300_units_equal_reference'] = bool(
        np.array_equal([s.units(i, 300) for i in held], R['months'][300]['units']))
    b0 = refs['ratio'] * refs['liab0']
    a = _pc(); s2 = m.Run[b0]; run(s2, kind); out['run_b_s'] = _pc() - a
    r3 = rss()
    a = _pc()
    nr = 0
    for t in range(600):
        h = R['months'][t]['held']
        nr += reads(form, s2, t, h) * len(h)
    out['all_months_s'] = _pc() - a
    out['all_months_reads'] = nr
    r4 = rss()
    out['all_months_units_equal_reference'] = all(
        np.array_equal([s2.units(i, t) for i in R['months'][t]['held']], R['months'][t]['units'])
        for t in range(0, 600, 7))
    out['rss'] = dict(before=r0, after_run_a=r1, after_month300=r2, after_run_b=r3,
                      after_all_months=r4)
    with open(HERE / 'results' / 'kpcost.jsonl', 'a') as f:
        f.write(json.dumps(out) + '\n')
    print(json.dumps(out))


if __name__ == '__main__':
    main()
