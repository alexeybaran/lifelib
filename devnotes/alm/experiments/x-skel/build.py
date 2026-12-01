"""Export the X-SKEL model and compile it with modelx-cython (adapted from dv01_sec/compiled.py).

    python build.py DIR            # export to DIR/model, trace sample.py, compile DIR/model_cy
    python build.py DIR --rate-hash   # same, Market.rate in the hash store instead of a
                                      # 361 x 1,202 dense array per Market item

The export is built on the shipped book, horizon 495 months, n_open 200 (n_open is a
reference reassigned at load).  Locked spaces as dv01_sec: ESG, Market, Data, Actual.
The compiler runs with --log-level INFO; its log is DIR/compile.log.
"""
import ast
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from skel.model import PRODUCT, SHOCK_STEPS_FILE, build_model  # noqa: E402

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path.insert(0, {skel!r})
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SAMPLE = '''"""Trace sample for X-SKEL: the shipped book, path 1, months -1..35 (three closes)."""
import sys
sys.setrecursionlimit(20_000)
from pathlib import Path
from model import mx_model as m
T = 36
s = 1
P, A, L = m.Portfolio[s], m.Assets[s], m.Liabilities[s]
J = len(m.Strategy.key_months())
closes = (-1, 11, 23)
for t in range(T):
    P.acc(t)
for a in range(0, T + 1):
    A.curve(a, -1)
for v in closes:
    for j in range(J):
        A.curve(v + 1, j)
L.actual_sums()
for v in closes:
    L.value(v, -1)
    for j in range(J):
        L.value(v, j)
    L.expected_flows(v)
A.opening_book(); A.opening_receipts()
for t in range(-1, T):
    P.cash(t); P.qty(t)
for t in range(T):
    P.market_value(t); P.id_cash(t); P.id_units(t); P.live_rows(t); P.created_rows(t)
    P.shortfall(t); P.receipts(t); P.trades(t)
    if P.is_decision(t):
        P.id_value(t); P.id_parts(t); P.gap_pre(t); P.gap_post(t); P.budget(t)
        P.cash_floor(t); L.sensitivities(t)
        d = (t + 1) // 12
        P.selection(d); P.cohort(d); P.cohort_size(d)
P.cohort_size(0); P.opening_target()
'''


def spec(rate_hash=False):
    sec = ast.literal_eval((PRODUCT / 'spec_sec.py').read_text())
    sizes = sec['spaces']['Projection']['cells_param_size']
    months = 497
    return {'spaces': {
        'ESG': {'cells_param_size': {**dict.fromkeys(('i', 'j', 'm', 'k'), 1801),
                                     'scen_id': (0, 1001)}},
        'Market': {'cells_param_size': {
            'maturity_month': 1801, 'tenor_month': 1801, 'n': 362,
            ('tenor_month', 'forward_month'): (361, 1202)},
            'cells': {'rate': {'max_dense_entries': 1 if rate_hash else 361 * 1202}}},
        'Actual': {'cells_param_size': dict(sizes)},
        'Valuation': {'cells_param_size': {**sizes, 'k': (-1, sizes['t']),
                                           'month': (-1, 601)}},
        'Liabilities': {'cells_param_size': {'t': (-1, months), 'v': (-1, months),
                                             'shock': (-1, 13), 'j': 13, 'n': 13}},
        'Assets': {'cells_param_size': {'a': months + 1, 'shock': (-1, 13), 'd': 43}},
        'Portfolio': {'cells_param_size': {'t': (-1, months), 'a': months + 1,
                                           'm': months + 1, 'd': 43,
                                           ('d', 'a'): (43, months + 1),
                                           ('d', 'm'): (43, months + 1)}},
    }}


def build(folder, rate_hash=False):
    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    model = build_model(n_open=200, horizon=495)
    try:
        (folder / SHOCK_STEPS_FILE).parent.mkdir(parents=True, exist_ok=True)
        for table in PRODUCT.glob('*.csv'):
            shutil.copyfile(table, folder / table.name)
        shutil.copyfile(PRODUCT / SHOCK_STEPS_FILE, folder / SHOCK_STEPS_FILE)
        if (folder / 'model').exists():
            shutil.rmtree(folder / 'model')
        model.export(folder / 'model', locked_spaces=['ESG', 'Market', 'Data', 'Actual'])
    finally:
        model.close()
    export_s = time.perf_counter() - start
    (folder / 'spec.py').write_text(repr(spec(rate_hash)) + '\n')
    (folder / 'sample.py').write_text(SAMPLE)
    t0 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([sys.executable, '-c', _ENTRY.format(skel=str(HERE)), 'model',
                               '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    compile_s = time.perf_counter() - t0
    print(f'export {export_s:.0f} s, trace+compile {compile_s:.0f} s, exit {done.returncode}')
    return done.returncode


if __name__ == '__main__':
    sys.exit(build(sys.argv[1], rate_hash='--rate-hash' in sys.argv))
