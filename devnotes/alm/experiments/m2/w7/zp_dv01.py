"""Candidate 2 on the full DV01: the cost of making a Valuation item, with and without zero pages.

usage: zp_dv01.py BUILD      (BUILD: lock/full_lock = memset, lock/full_zp = zero pages)
Loads the compiled full DV01 model on its own book, makes one warm-up item Valuation[-1, 0, 1, -1],
then 11 new items Valuation[-1, i, 1, -1] (i = 1 .. 11, policies of the 14-point book), timing each
creation and the RSS growth; then evaluates pv() on the last item (untimed check that it is usable).
Appends to results/zpcost.jsonl with form 'DV01'.
"""
import json
import os
import statistics as stt
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent


def rss():
    for ln in open('/proc/self/status'):
        if ln.startswith('VmRSS'):
            return int(ln.split()[1]) / 1024.0


def main(build, out):
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled
    from lock_run import load
    m = load(compiled, build)
    V = m.Valuation
    V[-1, 0, 1, -1]
    xs, r0 = [], rss()
    items = []
    for i in range(1, 12):
        a = time.perf_counter()
        items.append(V[-1, i, 1, -1])
        xs.append(time.perf_counter() - a)
    r1 = rss()
    out.update(item=dict(median=stt.median(xs), min=min(xs), max=max(xs)),
               rss_per_item_mb=(r1 - r0) / 11, basicsize=type(items[-1]).__basicsize__)
    names = [n for n in ('pv', 'liability_pv', 'pv_net_cf') if hasattr(items[-1], n)]
    if names:
        out['check'] = {names[0]: float(getattr(items[-1], names[0])())}


if __name__ == '__main__':
    build = Path(sys.argv[1]).resolve()
    sys.setrecursionlimit(20_000)
    threading.stack_size(268_435_455)
    out = dict(form='DV01', build=build.name, n=14, loadavg=os.getloadavg()[0],
               cpus=sorted(os.sched_getaffinity(0)))
    err = []

    def run():
        try:
            main(build, out)
        except BaseException as e:  # noqa: BLE001
            err.append(repr(e))
    th = threading.Thread(target=run)
    th.start()
    th.join()
    if err:
        out['error'] = err[0]
    with open(HERE / 'results' / os.environ.get('W7_ZPFILE', 'zpcost.jsonl'), 'a') as f:
        f.write(json.dumps(out) + '\n')
    print(json.dumps(out))
