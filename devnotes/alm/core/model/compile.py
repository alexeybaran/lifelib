"""Compile the exported core model with modelx-cython (dv01_sec's recipe).

usage: python -m model.compile DIR T
Exports to DIR/core_model, writes spec.py and sample.py, runs the compiler (log:
DIR/compile.log); the compiled package is DIR/core_model_cy.  almcore is NOT compiled into the
model package: Cells call the separately built almcore copy (one distribution of the kernel
types, ARCHITECTURE 6)."""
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

SAMPLE = '''"""Trace sample: the deterministic path, every month of the run, every read-back Cell."""
import sys
sys.setrecursionlimit(20_000)
_saved = list(sys.path)          # the compiler pops its own sys.path[0] after this sample
sys.path.append({root!r})
import almcore_path
sys.path[:] = _saved + [p for p in sys.path if p not in _saved]
from core_model import mx_model as m
T = {T}
s = 0
P, L = m.Path[s], m.Liabilities[s]
M = {sample_months}           # months traced (types are what the trace is for; sizes come from the spec)
closes = [t for t in range(-1, min(T, M) - 1) if (t + 1) % 12 == 0]
for v in closes:
    L.value(v, -1)
    L.sensitivities(v)
L.expected_flows(-1)
for r in {runs}:
    R = P.Run[r]
    last = min(R.last(), R.v0() + M - 1)
    for t in range(R.v0() - 1, last + 1):
        R.cash(t); R.coll(t); R.qty(t); R.value(t)
    for t in range(R.v0(), last + 1):
        R.month_row(t)
'''


def spec(T, n_shocks):
    sec = ast.literal_eval((build.PRODUCT / 'spec_sec.py').read_text())
    sizes = sec['spaces']['Projection']['cells_param_size']
    big = 2147483647
    return {'spaces': {
        'ESG': {'cells_param_size': {**dict.fromkeys(('i', 'j', 'm', 'k'), 1801)}},
        'Market': {'cells_param_size': {'maturity_month': 1801, 'tenor_month': 1801,
                                        'forward_month': 1801},
                   'cells': {'rate': {'max_dense_entries': 1}}},
        'Actual': {'cells_param_size': dict(sizes)},
        'Valuation': {'cells_param_size': {**sizes, 'k': (-1, sizes['t']), 'month': (-1, 601)}},
        'CalibActual': {'cells_param_size': dict(sizes)},
        'CalibValuation': {'cells_param_size': {**sizes, 'k': (-1, sizes['t']), 'month': (-1, 601)}},
        'Scenarios': {'cells_param_size': {'s': big, 'shock': (-1, n_shocks), 'v': (0, T + 2),
                                           'm': (0, T + 2)}},
        'Liabilities': {'cells_param_size': {'t': (-1, T + 1), 'v': (-1, T + 1),
                                             'shock': (-1, n_shocks), 'j': (0, n_shocks)}},
        # a nested Space is declared inside its parent's 'spaces' (Path -> Run)
        'Path': {'cells_param_size': {'t': (-1, T + 1), 'j': (-1, n_shocks), 'v': (-1, T + 1)},
                 'spaces': {'Run': {'cells_param_size': {'t': (-1, T + 1), 'd': big,
                                                         'sign': (-1, 2)}}}},
        'Supplier': {'cells_param_size': {'i': (-1, T + 1), 'm': (-1, T + 2), 'j': (0, 2),
                                          'node': (0, T + 2), 'shock': (-1, n_shocks),
                                          'dm': (0, T + 1)}},
        'Universe': {'cells_param_size': {'t': (-1, T + 1)}},
        'Compression': {'cells_param_size': {'idx': 100001}},     # policies: any book size
    }}


def compile_model(folder, T, runs=(0, 1), python=None, sample_months=None, **kw):
    folder = Path(folder).resolve()
    t0 = time.perf_counter()
    ex = export.export(folder, T, **kw)
    root = str(HERE.parent)
    n_shocks = build.N_RISK + 2
    (folder / 'spec.py').write_text(repr(spec(T, n_shocks)) + '\n')
    (folder / 'sample.py').write_text(SAMPLE.format(root=root, T=T, runs=tuple(runs),
                                                    sample_months=sample_months or T))
    t1 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([python or sys.executable, '-c', _ENTRY.format(root=root), export.PKG,
                               '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    print(f'export {ex:.0f} s, trace+compile {time.perf_counter() - t1:.0f} s, '
          f'total {time.perf_counter() - t0:.0f} s, exit {done.returncode}')
    return done.returncode


if __name__ == '__main__':
    sys.exit(compile_model(sys.argv[1], int(sys.argv[2])))
