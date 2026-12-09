"""DV01 SEC: one pooled report (one path, years 0-2) on the compiled or exported build.
usage: dv01_run.py BUILD {cy|py} [count|time|cg] [policies]"""
import sys, time, json, importlib
sys.setrecursionlimit(20000)
import threading; threading.stack_size(268_435_455)
from pathlib import Path
folder = Path(sys.argv[1]).resolve(); kind = sys.argv[2]; mode = sys.argv[3]
sys.path.insert(0, str(folder))
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import report, compiled
TABLES = compiled.TABLES
def load():
    pkg = 'model_cy' if kind == 'cy' else 'model'
    model = importlib.import_module(pkg).mx_model
    model.path = (Path(sys.argv[5]) if len(sys.argv) > 5 else folder) / 'model'
    for t in (*TABLES, 'shock_key_months'):
        getattr(model.Data, t)()
    model.ESG.param_table(); model.ESG.curve_knots()
    return model
def main():
    model = load()
    if mode == 'count':
        import collections
        cnt = collections.Counter()
        def prof(frame, event, arg):
            if event == 'call':
                n = frame.f_code.co_name
                if n.startswith('_f_'):
                    s = frame.f_locals.get('self')
                    cnt[(type(s).__name__, n)] += 1
        sys.setprofile(prof)
        t0 = time.perf_counter()
        dv, cs = report.pooled_report(model, 1, 2, 1)
        dt = time.perf_counter() - t0
        sys.setprofile(None)
        by = collections.Counter()
        for (c, n), v in cnt.items(): by[c] += v
        print(json.dumps({'seconds_profiled': dt, 'evals_by_space': by, 'total': sum(by.values()),
                          'dv01_total': float(dv.to_numpy().sum()), 'cs01_total': float(cs.to_numpy().sum()),
                          'top': [(f'{c}.{n}', v) for (c, n), v in cnt.most_common(25)]}))
    else:
        t0 = time.perf_counter()
        dv, cs = report.pooled_report(model, 1, 2, 1)
        dt = time.perf_counter() - t0
        print(json.dumps({'seconds': dt, 'dv01_total': float(dv.to_numpy().sum()),
                          'cs01_total': float(cs.to_numpy().sum()),
                          'dv01': dv.to_numpy().tolist(), 'cs01': cs.to_numpy().tolist()}))
t = threading.Thread(target=main); t.start(); t.join()
