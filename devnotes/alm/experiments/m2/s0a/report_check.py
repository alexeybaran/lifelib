"""The shipped DV01 report on a full build: dv01_sec.report.collect_report and pooled_report, path 1,
years 0-2, 1 worker, the build's own book (14 points, 12 tenors).
usage: report_check.py BUILD [--json OUT]. Prints the totals, whether DV01 equals the test constant
1213.0078861005604, and writes every DV01 and CS01 value as float.hex."""
import importlib
import json
import sys
import threading
from pathlib import Path

sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
REF = 1213.0078861005604


def main(out):
    folder = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(folder))
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import report, compiled
    model = importlib.import_module('model_cy').mx_model
    model.path = folder / 'model'
    for t in (*compiled.TABLES, 'shock_key_months'):
        getattr(model.Data, t)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    for name, fn in (('collect', report.collect_report), ('pooled', report.pooled_report)):
        dv, cs = fn(model, 1, 2, 1)
        total = float(dv.to_numpy().sum())
        out[name] = {'dv01_total': total, 'cs01_total': float(cs.to_numpy().sum()),
                     'dv01_equals_reference': total == REF,
                     'dv01': [x.hex() for x in dv.to_numpy().ravel().tolist()],
                     'cs01': [x.hex() for x in cs.to_numpy().ravel().tolist()]}


out = {}
th = threading.Thread(target=main, args=(out,))
th.start()
th.join()
if '--json' in sys.argv:
    Path(sys.argv[sys.argv.index('--json') + 1]).write_text(json.dumps(out) + '\n')
print(json.dumps({k: {kk: v[kk] for kk in ('dv01_total', 'cs01_total', 'dv01_equals_reference')}
                  for k, v in out.items()}))
