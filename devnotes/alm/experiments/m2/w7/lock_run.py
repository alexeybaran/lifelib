"""Candidate 5: one timed run of a lock or nolock build (see lock_build.sh), in this process.

W7_WORKERS=N (lite): the collect's worker threads (candidate 4, free-threaded runs).
usage: lock_run.py lite BUILD BOOK   Valuation.collect(-1, 1, -1) of the lite liability (N3's read)
       lock_run.py full BUILD BOOK   dv01_sec.report.collect_report(model, 1, 2, 1), 1 worker
BOOK is an input folder (S0a layout) or 'own' (the build's own book).  Appends one line to
results/$W7_TIMEFILE (default lock_time.jsonl): seconds, the results as hex and a digest, and for
'full' on the build's own book whether DV01 equals 1213.0078861005604.
"""
import hashlib
import importlib
import json
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = 1213.0078861005604
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'mva_factor_table', 'withdrawal_table', 'rate_scenario')


def lite(build, book, out):
    sys.path.append(str(build))
    m = importlib.import_module('model_cy').mx_model
    assert Path(importlib.import_module('model_cy._mx_classes').__file__).suffix == '.so'
    m.path = (build if book == 'own' else Path(book)) / 'model'
    from model_cy import _mx_model  # noqa: F401
    for t in TABLES:
        if hasattr(m.Data, t):
            getattr(m.Data, t)()
    m.ESG.param_table()
    m.ESG.curve_knots()
    if os.environ.get('W7_WORKERS'):         # candidate 4: collect workers (threads)
        m._mx_collect_workers = out['workers'] = int(os.environ['W7_WORKERS'])
    t0 = time.perf_counter()
    s = m.Valuation.collect(-1, 1, -1).sum
    out['seconds'] = time.perf_counter() - t0
    cf = [s.cf[k] for k in sorted(s.cf)]
    out.update(pv=s.pv.hex(), cf_keys=len(cf), policies=len(m.Valuation.point_indices()),
               digest=hashlib.sha256(b''.join(x.hex().encode() for x in [s.pv, *cf])).hexdigest()[:16])


def load(compiled, folder, input_dir=None):
    """compiled.load without its build-stamp check (these copies were built by archived compilers)."""
    sys.path.insert(0, str(folder))
    model = importlib.import_module('model_cy').mx_model
    assert Path(importlib.import_module('model_cy._mx_classes').__file__).suffix == '.so'
    model.path = Path(input_dir or folder).resolve() / 'model'
    for table in (*compiled.TABLES, 'shock_key_months'):
        getattr(model.Data, table)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    return model


def full(build, book, out):
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled, report
    model = load(compiled, build, None if book == 'own' else book)
    t0 = time.perf_counter()
    dv, cs = report.collect_report(model, 1, 2, 1)
    out['seconds'] = time.perf_counter() - t0
    vals = [*dv.to_numpy().ravel().tolist(), *cs.to_numpy().ravel().tolist()]
    out.update(dv01_total=float(dv.to_numpy().sum()), cs01_total=float(cs.to_numpy().sum()),
               policies=len(model.Valuation.point_indices()),
               digest=hashlib.sha256(b''.join(x.hex().encode() for x in vals)).hexdigest()[:16])
    if book == 'own':
        out['dv01_equals_reference'] = out['dv01_total'] == REF


def main():
    kind, build, book = sys.argv[1], Path(sys.argv[2]).resolve(), sys.argv[3]
    sys.setrecursionlimit(20_000)
    threading.stack_size(268_435_455)
    out = dict(kind=kind, build=build.name, book=Path(book).name, pid=os.getpid(),
               affinity=sorted(os.sched_getaffinity(0)), load=os.getloadavg()[0])
    err = []

    def run():
        try:
            (lite if kind == 'lite' else full)(build, book, out)
        except BaseException as e:  # noqa: BLE001
            err.append(repr(e))
    th = threading.Thread(target=run)
    th.start()
    th.join()
    if err:
        out['error'] = err[0]
    out['python'] = sys.version.split()[0] + ('t' if hasattr(sys, '_is_gil_enabled') and
                                              'free-threading' in sys.version else '')
    out['gil'] = getattr(sys, '_is_gil_enabled', lambda: True)()
    with open(HERE / 'results' / os.environ.get('W7_TIMEFILE', 'lock_time.jsonl'), 'a') as f:
        f.write(json.dumps(out) + '\n')
    print(json.dumps(out))


if __name__ == '__main__':
    main()
