"""Compile the exported X-OPT2 portfolio model with modelx-cython (X-INT's recipe).
usage: python portfolio/compile.py DIR N M
Exports to DIR/xopt2_model, writes spec.py and sample.py (the trace: one 600-month run), runs
the compiler (log: DIR/compile.log); the compiled package is DIR/xopt2_model_cy.  almopt, xo
and the compiled decision kernel are NOT compiled into the model: Cells call them."""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
import export                                           # noqa: E402

ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
sys.path[:0] = [{root!r}, {port!r}]
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SAMPLE = '''"""Trace sample: one 600-month run and every Cell the reports read."""
import sys
sys.setrecursionlimit(20_000)
_saved = list(sys.path)
sys.path.extend([{root!r}, {port!r}])
import almopt, xo, funding, model
sys.path[:] = _saved + [p for p in sys.path if p not in _saved]
from xopt2_model import mx_model as m
s = m.Portfolio
for t in range(600):
    s.cash(t)
for t in range(600):
    s.live_units(t); s.trades(t); s.id_cash(t); s.id_units(t); s.id_value(t)
    if s.is_decision(t):
        s.market_value(t); s.mtm(t); s.mtm_post(t)
'''


def spec():
    return {'spaces': {'Portfolio': {'cells_param_size': {'t': (-2, 601), 'd': (0, 52),
                                                          'a': (0, 601), 'c': (0, 52)}},
                       'Strategy': {'cells_param_size': {'d': (0, 52)}}}}


def compile_model(folder, N, M):
    folder = Path(folder).resolve()
    t0 = time.perf_counter()
    ex = export.export(folder, N, M)
    root, port = str(HERE.parent), str(HERE)
    (folder / 'spec.py').write_text(repr(spec()) + '\n')
    (folder / 'sample.py').write_text(SAMPLE.format(root=root, port=port))
    t1 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([sys.executable, '-c', ENTRY.format(root=root, port=port),
                               export.PKG, '--sample', 'sample.py', '--spec', 'spec.py',
                               '--log-level', 'INFO'],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT)
    print(f'export {ex:.1f} s, trace+compile {time.perf_counter() - t1:.0f} s, '
          f'total {time.perf_counter() - t0:.0f} s, exit {done.returncode}')
    return done.returncode


if __name__ == '__main__':
    sys.exit(compile_model(sys.argv[1], int(sys.argv[2]), int(sys.argv[3])))
