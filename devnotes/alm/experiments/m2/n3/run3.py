"""N3 runs: form K linked (compiled) on run 0's path, and N1's form K (compiled) for comparison.

usage:
  python run3.py dump FORM FEED N            -> /root/alm_build/m2/n3/dump/FORM_FEED_N.npz
  quiet-run taskset -c 3 python run3.py time FEED N [REPS]   -> results/time.jsonl (one line)
FORM: KL (this stage, build $N3_ASSET, liability build $N3_LIAB) or K (N1's compiled form K,
/root/alm_build/m2/n1/c2/K, captured arrays as References: FEED must be cap).
FEED: cap (the captured arrays through the link: nlink.CapturedSource), sec7 / sec14 (the compiled
liability model on the 7 twin / 14 shipped policies).
N: 100 or 5000 opening instruments.

``dump`` records, for item Run[0] (first run on the path) and Run[1] (a repeat, new item), every
month's cash_rep, value, cash(k), coll(n), mv, and for KL liab(t), liab_pv and Liab.cf(t).

``time``, one process: load (path arrays; liability package and its tables; asset package), then
  liability   Liab.res(): the liability model's collect, once per path
  link_path   Liab.pv() and Liab.pay_vec(): the collected sums into the array (once per path)
  first run   Run[0] (item creation + 600 months), with its link reads per item: lpay() (one
              call into Liab, the array held by the item) and liab_pv() -- timed apart as
              link_item before the months, which then read liab(t) natively
  repeats     Run[1..REPS] the same (the path's liability results are cached)
"""
import json
import os
import resource
import sys
import threading
import time
from pathlib import Path

import nenv
import numpy as np
from nenv import ref
import nalm
import nlink

HERE = nenv.HERE
B_SEQ = json.load(open(nenv.N1 / 'results' / 'b_sequence.json'))
AMOUNTS = [0.0] * 5 + list(B_SEQ)
ASSET = Path(os.environ.get('N3_ASSET', str(nenv.OUT / 'a' / 'KL_O3')))
N1_K = Path('/root/alm_build/m2/n1/c2/K')
_pc = time.perf_counter


def source(feed, path):
    if feed == 'cap':
        return nlink.CapturedSource(path), None
    L = nlink.load_sec(nenv.LIAB_BUILD, nenv.BOOKS[int(feed[3:])])
    return L.Valuation, L


def load(form, feed, n):
    t0 = _pc()
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = nalm.path_arrays(path, spec, S)
    t1 = _pc()
    if form == 'K':
        if feed != 'cap':
            raise ValueError("N1's form K reads the captured arrays only")
        sys.path.insert(0, str(N1_K / 'cy'))
        m = __import__('NK_nomx_cy').mx_model
        nalm.attach(m, refs, tb, AMOUNTS)
        return m, None, dict(path_s=t1 - t0, liab_load_s=0.0, asset_load_s=_pc() - t1)
    src, L = source(feed, path)
    t2 = _pc()
    sys.path.insert(0, str(ASSET / 'cy'))
    mod = __import__('NKL_nomx_cy')
    cls = __import__('NKL_nomx_cy._mx_classes', fromlist=['x'])
    assert Path(cls.__file__).suffix == '.so', cls.__file__
    m = mod.mx_model
    nlink.attach_kl(m, refs, tb, src, AMOUNTS)
    t3 = _pc()
    return m, L, dict(path_s=t1 - t0, liab_load_s=t2 - t1, asset_load_s=t3 - t2)


def dump(form, feed, n):
    m, L, _ = load(form, feed, n)
    out = {}
    for r in (0, 1):
        s = m.Run[r]
        cr, v = nalm.run_months(s)
        out[f'r{r}_cash_rep'] = cr
        out[f'r{r}_value'] = v
        out[f'r{r}_cash'] = np.array([[s.cash(k, t) for k in range(2)] for t in range(600)])
        out[f'r{r}_coll'] = np.array([[s.coll(j, t) for j in range(3)] for t in range(600)])
        out[f'r{r}_mv'] = np.array([s.mv(t) for t in range(600)])
        if form == 'KL':
            out[f'r{r}_liab'] = np.array([s.liab(t) for t in range(600)])
            out[f'r{r}_liab_pv'] = np.array([s.liab_pv()])
    if form == 'KL':
        out['Liab_cf'] = np.array([m.Liab.cf(t) for t in range(600)])
        out['Liab_pv'] = np.array([m.Liab.pv()])
    d = nenv.OUT / 'dump'
    d.mkdir(exist_ok=True)
    tag = os.environ.get('N3_TAG', ASSET.name if form == 'KL' else 'n1c2')
    np.savez(d / f'{form}_{feed}_{n}_{tag}.npz', **out)
    print('dumped', form, feed, n, tag, float(out['r0_value'][-1]))


def timing(feed, n, reps):
    load_avg = os.getloadavg()
    m, L, ld = load('KL', feed, n)
    rec = dict(feed=feed, n=n, asset=ASSET.name, liab=nenv.LIAB_BUILD.name, loadavg_start=load_avg,
               **ld)
    t0 = _pc()
    m.Liab.res()
    t1 = _pc()
    m.Liab.pv()
    m.Liab.pay_vec()
    t2 = _pc()
    rec['liability_s'] = t1 - t0
    rec['link_path_s'] = t2 - t1
    runs = []
    for r in range(1 + reps):
        c0 = time.process_time()
        a = _pc()
        s = m.Run[r]
        b = _pc()
        s.lpay()
        s.liab_pv()
        c = _pc()
        cr, v = nalm.run_months(s)
        d = _pc()
        runs.append(dict(run='first' if r == 0 else 'repeat', item_s=b - a, link_item_s=c - b,
                         months_s=d - c, asset_s=(b - a) + (d - c), wall_s=d - a,
                         cpu_s=time.process_time() - c0, end_value=float(v[-1])))
    rec['runs'] = runs
    rec['maxrss_mb'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    with open(HERE / 'results' / 'time.jsonl', 'a') as f:
        f.write(json.dumps(rec) + '\n')
    print(json.dumps(dict(feed=feed, n=n, liability=round(rec['liability_s'], 4),
                          link_path=round(rec['link_path_s'], 6),
                          first=round(runs[0]['wall_s'], 4),
                          repeat=[round(x['wall_s'], 4) for x in runs[1:]])))


def main(a, box):
    sys.setrecursionlimit(100000)
    try:
        if a[0] == 'dump':
            dump(a[1], a[2], int(a[3]))
        elif a[0] == 'time':
            timing(a[1], int(a[2]), int(a[3]) if len(a) > 3 else 4)
        box.append(0)
    except BaseException:
        import traceback
        traceback.print_exc()
        box.append(1)


if __name__ == '__main__':
    threading.stack_size(268_435_455)
    box = []
    th = threading.Thread(target=main, args=(sys.argv[1:], box))
    th.start()
    th.join()
    sys.exit(box[0] if box else 1)
