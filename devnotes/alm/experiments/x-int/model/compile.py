"""Compile the exported integrated model with modelx-cython (dv01_sec's recipe).

usage: python -m model.compile DIR T
Exports to DIR/xint_model, writes spec.py and sample.py, runs the compiler (log:
DIR/compile.log); the compiled package is DIR/xint_model_cy.  almcore is NOT compiled into
the model package: Cells call the separately built almcore copy (one distribution of the
kernel types, ARCHITECTURE 6)."""
import ast
import subprocess
import sys
import time
from pathlib import Path

from . import build, export

HERE = Path(__file__).resolve().parent

_ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path.insert(0, {root!r})
import almcore_path
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SAMPLE = '''"""Trace sample: the deterministic path, every month of the run, every report Cell."""
import sys
sys.setrecursionlimit(20_000)
_saved = list(sys.path)          # the compiler pops its own sys.path[0] after this sample
sys.path.append({root!r})
import almcore_path
sys.path[:] = _saved + [p for p in sys.path if p not in _saved]
from xint_model import mx_model as m
T = {T}
s = 0
P, A, L, R = m.Portfolio[s], m.Assets[s], m.Liabilities[s], m.Results[s]
closes = [t for t in range(-1, T - 1) if (t + 1) % 12 == 0]
L.actual_sums()
for v in closes:
    L.value(v, -1)
    for j in range(5):
        L.value(v, j)
    L.sensitivities(v)
L.expected_flows(-1)
A.opening_R()
for t in range(-1, T):
    A.opening_val(t)
    P.cash(t); P.coll(t); P.qty(t)
for t in range(T):
    R.month_row(t)
    if P.is_decision(t):
        R.decision_row(t)
R.by_family(T - 1)
'''


def spec(T):
    sec = ast.literal_eval((build.PRODUCT / 'spec_sec.py').read_text())
    sizes = sec['spaces']['Projection']['cells_param_size']
    return {'spaces': {
        'ESG': {'cells_param_size': {**dict.fromkeys(('i', 'j', 'm', 'k'), 1801)}},
        'Market': {'cells_param_size': {'maturity_month': 1801, 'tenor_month': 1801},
                   'cells': {'rate': {'max_dense_entries': 1}}},
        'Actual': {'cells_param_size': dict(sizes)},
        'Valuation': {'cells_param_size': {**sizes, 'k': (-1, sizes['t']),
                                           'month': (-1, 601)}},
        'Scenarios': {'cells_param_size': {'scen_id': 2147483647, 'shock': (-1, 16),
                                           'as_of_month': (0, T + 2), 'm': (0, T + 2)}},
        'Liabilities': {'cells_param_size': {'t': (-1, T + 1), 'v': (-1, T + 1),
                                             'shock': (-1, 16), 'j': 16}},
        'Portfolio': {'cells_param_size': {'t': (-1, T + 1), 'd': (0, T // 12 + 2)}},
    }}


def compile_model(folder, T):
    folder = Path(folder).resolve()
    t0 = time.perf_counter()
    ex = export.export(folder, T)
    root = str(HERE.parent)
    (folder / 'spec.py').write_text(repr(spec(T)) + '\n')
    (folder / 'sample.py').write_text(SAMPLE.format(root=root, T=T))
    t1 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([sys.executable, '-c', _ENTRY.format(root=root), export.PKG,
                               '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    print(f'export {ex:.0f} s, trace+compile {time.perf_counter() - t1:.0f} s, '
          f'total {time.perf_counter() - t0:.0f} s, exit {done.returncode}')
    return done.returncode


if __name__ == '__main__':
    sys.exit(compile_model(sys.argv[1], int(sys.argv[2])))
