"""Compile the toy model of probe_shapes.py with mx2cy and run the same shapes compiled.

    python compile_toy.py BUILD_DIR [--build]
"""
import importlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

ENTRY = """
import sys, threading
sys.setrecursionlimit(20_000)
threading.stack_size(268_435_455)
from modelx_cython.cli import entry_point_main
sys.argv[0] = 'modelx_cython'
entry_point_main()
"""

SAMPLE = """
import premsolve
from Toy_nomx import mx_model as m
for i in range(5):
    premsolve.root(lambda p: m.Proj[i, p].residual(), 1.0, 50.0, xtol=1e-10)
    m.ProjR.prem_ref = 2.0
    m.ProjR[i].residual()
m.Calib[2].premium_lambda()
m.Calib.collect()
m.CalibC.collect()
m.CalibC[1].premium_lambda()
m.CalibC[1].premium_bound()
m.Book.scale()
m.Book.scale_lambda()
"""


def build(folder):
    import probe_shapes
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name in ('Toy_nomx', 'Toy_nomx_cy'):
        if (folder / name).exists():
            shutil.rmtree(folder / name)
    m = probe_shapes.build()
    m.export(folder / 'Toy_nomx')
    m.close()
    (folder / 'sample.py').write_text(SAMPLE % {'here': str(HERE)})
    (folder / 'spec.py').write_text(repr({'spaces': {
        'Proj': {'cells_param_size': {'t': 30}}, 'ProjR': {'cells_param_size': {'t': 30}},
        'Calib': {'spaces': {'Trial': {'cells_param_size': {'t': 30}}}},
        'Base': {'cells_param_size': {'t': 30}}}}) + '\n')
    t0 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as log:
        import os
        env = dict(os.environ, PYTHONPATH=str(HERE))
        done = subprocess.run([sys.executable, '-c', ENTRY, 'Toy_nomx', '--sample', 'sample.py',
                               '--spec', 'spec.py', '--log-level', 'INFO'], cwd=folder,
                              stdout=log, stderr=subprocess.STDOUT, env=env)
    print('compile exit', done.returncode, 'in', round(time.perf_counter() - t0, 1), 's')


def run(folder):
    import premsolve
    from probe_shapes import ORACLE, probe, RESULTS
    sys.path.insert(0, str(folder))
    mod = importlib.import_module('Toy_nomx_cy')
    em = mod.mx_model
    cls = importlib.import_module('Toy_nomx_cy._mx_classes')
    print('compiled module:', cls.__file__)
    assert cls.__file__.endswith('.so'), 'not compiled'

    @probe('compiled (i) script root over Proj[idx, p]')
    def _():
        out = [premsolve.root(lambda p: em.Proj[i, p].residual(), 1.0, 50.0, xtol=1e-10).x
               for i in range(5)]
        assert max(abs(a - b) for a, b in zip(out, ORACLE)) < 1e-8
        return 'matches'

    @probe('compiled (i) root_item (solver-owned evaluation, releases items)')
    def _():
        out = [premsolve.root_item(em.Proj, (i,), 'residual', 1.0, 50.0, xtol=1e-10).x
               for i in range(5)]
        assert max(abs(a - b) for a, b in zip(out, ORACLE)) < 1e-8
        return 'matches'

    @probe('compiled (ii) Reference, new item per trial')
    def _():
        out = []
        for i in range(5):
            def f(p):
                em.ProjR.prem_ref = p
                v = em.ProjR[i].residual()
                del em.ProjR[i]
                return v
            out.append(premsolve.root(f, 1.0, 50.0, xtol=1e-10).x)
        err = max(abs(a - b) for a, b in zip(out, ORACLE))
        assert err < 1e-8, err
        return f'max error {err:.2g}'

    @probe('compiled (C) Calib[2].premium_lambda()')
    def _():
        v = em.Calib[2].premium_lambda()
        assert abs(v - ORACLE[2]) < 1e-8
        return 'matches'

    @probe('compiled (C) Calib.collect()')
    def _():
        r = em.Calib.collect()
        v = [r.individual[i].premium for i in range(5)]
        assert max(abs(a - b) for a, b in zip(v, ORACLE)) < 1e-8
        return 'matches'

    @probe('compiled (iii) CalibC.collect() bound Cell')
    def _():
        r = em.CalibC.collect()
        v = [r.individual[i].premium for i in range(5)]
        assert max(abs(a - b) for a, b in zip(v, ORACLE)) < 1e-8
        return 'matches'

    @probe('compiled (iii) lambda')
    def _():
        v = em.CalibC[1].premium_lambda()
        assert abs(v - ORACLE[1]) < 1e-8
        return 'matches'

    @probe('compiled (3) Book.scale()')
    def _():
        return f'{em.Book.scale():.10f}'

    @probe('compiled (3) Book.scale_lambda()')
    def _():
        return f'{em.Book.scale_lambda():.10f}'

    for name in ('premium_lambda', 'premium_bound', 'residual'):
        for space in ('CalibC', 'Calib'):
            meth = getattr(type(getattr(em, space)), name, None)
            print(f'{space}.{name}: {type(meth).__name__}')


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    if '--build' in sys.argv:
        build(folder)
    run(folder)
