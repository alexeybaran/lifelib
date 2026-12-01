"""Lockstep solve over all 9 paths with Trial2.collect on 1 and 4 worker threads (3.14t export).

    /home/user/.venv-alm-ft/bin/python run_lockstep_ft.py --workers 4 --out results/lockstep_ft_w4.json

The model is exported with Data and Path locked (collect with workers needs every Space the
items read to be locked); path data is prepared serially first, then each bisection iteration
is one Trial2.collect(bvec, strat) whose 9 private items are evaluated by the workers.
"""
import argparse
import importlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build      # noqa: E402
import sbadata    # noqa: E402


def export_locked(params):
    import shutil
    import sbamodel
    tag = build.tag_of(params, ('E2', 'locked'))
    folder = build.BUILD / 'export_locked' / tag
    if not (folder / tag / '__init__.py').exists():
        folder.mkdir(parents=True, exist_ok=True)
        for f in build.MODULES:
            shutil.copyfile(os.path.join(HERE, f), folder / f)
        m = sbamodel.build_model(params, variants=('E2',))
        try:
            m.export(folder / tag, locked_spaces=['Data', 'Path'])
        finally:
            m.close()
    return folder, tag


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--case', default='cert_kink')
    ap.add_argument('--n-bonds', type=int, default=5000)
    ap.add_argument('--rtol', type=float, default=1e-6)
    ap.add_argument('--out')
    a = ap.parse_args()
    strat, params = build.case_params(a.case, a.n_bonds)
    folder, tag = export_locked(params)
    sys.path.insert(0, str(folder))
    m = importlib.import_module(tag).mx_model
    m._mx_collect_workers = a.workers
    K = len(sbadata.SHIFTS)
    t0 = time.perf_counter()
    his = []
    for k in range(K):
        p = m.Path[k]
        p.unit_receipts(), p.unit_values(), p.liab(), p.cash_growth(), p.borrow_growth()
        p.deflator()
        his.append(p.hi())
    m.Data.book(), m.Data.v0(), m.Data.order()
    t1 = time.perf_counter()
    lo, hi = [0.0] * K, list(his)
    calls = 0
    while any(h - l > a.rtol * h for l, h in zip(lo, hi)):
        mid = tuple(l + 0.5 * (h - l) if h - l > a.rtol * h else h for l, h in zip(lo, hi))
        r = m.Trial2.collect(mid, strat).individual
        calls += 1
        for k in range(K):
            if mid[k] != hi[k]:
                if r[k].min_liq >= 0.0:
                    hi[k] = mid[k]
                else:
                    lo[k] = mid[k]
    t2 = time.perf_counter()
    out = {'python': sys.version, 'gil_enabled': getattr(sys, '_is_gil_enabled', lambda: True)(),
           'workers': a.workers, 'case': a.case, 'n_bonds': a.n_bonds, 'collect_calls': calls,
           'items': calls * K, 'prep_s': t1 - t0, 'solve_s': t2 - t1,
           'x': hi, 'loadavg': os.getloadavg()}
    s = json.dumps(out, indent=1)
    if a.out:
        open(a.out, 'w').write(s)
    print(s)


if __name__ == '__main__':
    main()
