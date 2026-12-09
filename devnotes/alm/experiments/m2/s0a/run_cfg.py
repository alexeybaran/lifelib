"""S0a liability run: what the asset side reads from the DV01 model, on the collect route.

usage: run_cfg.py BUILD [--input DIR] [--months -1] [--shocks -1,0] [--kind cy|py]
                  [--workers 1] [--json OUT] [--quiet]

In this process: import the compiled (``cy``) or exported (``py``) package in BUILD, point it at
the book in DIR (default BUILD), read the input tables (``load`` seconds), then time one run:
``Actual.collect(1)`` with the openings at the months after the closes, and
``Valuation.collect(month, 1, shock)`` for every month and shock (``run`` seconds).  Prints one
JSON line: seconds, and every collected value as float.hex (the Valuation sums ``pv`` and ``cf``,
and Actual's individual openings where the model has Actual).
"""
import argparse
import importlib
import json
import sys
import threading
import time
from pathlib import Path

sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)

TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')


def enc(x):
    if isinstance(x, float):
        return x.hex()
    if isinstance(x, dict):
        return {str(k): enc(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [enc(v) for v in x]
    return repr(x)


def fields(result):
    f = getattr(result, '_fields', None)
    if f is None:
        f = object.__getattribute__(result, '_CollectResult__storage')
    return {k: f[k] for k in list(f)}


def main(a, out):
    folder = Path(a.build).resolve()
    sys.path.insert(0, str(folder))
    t0 = time.perf_counter()
    pkg = 'model_cy' if a.kind == 'cy' else 'model'
    model = importlib.import_module(pkg).mx_model
    if a.kind == 'cy':
        classes = importlib.import_module(f'{pkg}._mx_classes')
        assert Path(classes.__file__).suffix in ('.so', '.pyd'), classes.__file__
    model.path = Path(a.input or folder).resolve() / 'model'
    for t in (*TABLES, 'shock_key_months'):
        getattr(model.Data, t)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    t1 = time.perf_counter()
    months = [int(m) for m in a.months.split(',')]
    shocks = [int(s) for s in a.shocks.split(',')]
    model._mx_collect_workers = a.workers
    valuation = model.Valuation
    actual = getattr(model, 'Actual', None)     # the lite model without Actual has none
    openings = tuple(m + 1 for m in months)
    t2 = time.perf_counter()
    act = None
    if actual is not None:
        if tuple(actual.opening_months) != openings:
            actual.opening_months = openings
        valuation.collect_history = True
        act = actual.collect(1)
    res = {}
    for m in months:
        for s in shocks:
            res[m, s] = valuation.collect(m, 1, s)
    if actual is not None:
        valuation.collect_history = False
    t3 = time.perf_counter()
    rec = {'load': t1 - t0, 'run': t3 - t2, 'policies': len(valuation.point_indices()),
           'months': months, 'shocks': shocks}
    if not a.quiet:
        rec['valuation'] = {f'{m},{s}': enc(fields(r.sum)) for (m, s), r in res.items()}
        if act is not None:
            rec['actual_individual'] = {str(k): enc(fields(v))
                                        for k, v in act.individual.items()}
    out.append(rec)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('build')
    p.add_argument('--input')
    p.add_argument('--months', default='-1')
    p.add_argument('--shocks', default='-1,0')
    p.add_argument('--kind', default='cy')
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--json')
    p.add_argument('--quiet', action='store_true')
    args = p.parse_args()
    out = []
    th = threading.Thread(target=main, args=(args, out))
    th.start()
    th.join()
    if not out:
        sys.exit('run failed')
    line = json.dumps(out[0])
    if args.json:
        Path(args.json).write_text(line + '\n')
    print(json.dumps({k: out[0][k] for k in ('load', 'run', 'policies', 'months', 'shocks')}))
