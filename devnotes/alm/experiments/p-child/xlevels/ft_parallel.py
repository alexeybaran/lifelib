"""(4b) Why compiled Path.collect with a child Space ran serially on 3.14t, and a variant that
runs in parallel.

modelx-cython's collect hook evaluates items synchronously when a child Space class defines
``_mx_apply_formula`` (a Space formula that binds References per item, here Trial's
``{'refs': {'path': pspace}}``): ``child_bindings_known=False`` (modelx_cython/collect.py,
member_specs).  Variant L2p: Trial's Space formula returns None and its Cells read the path
through the relative Reference directly (``pspace.unit_values()``), so no per-item binding.

    FT=/home/user/.venv-alm-ft/bin/python
    $FT ft_parallel.py build                      # export + compile (Data locked)
    $FT ft_parallel.py run --workers 4 --case hom --method 2 [--release] --out ...
"""
import argparse
import importlib
import inspect
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'cells'))
import xlbuild      # noqa: E402
import xlmon        # noqa: E402

# XLEV_ACC selects how Trial's Cells reach the path item: 'pspace.' (relative Reference; works in
# export/compiled, NOT in live modelx, where it resolves to the static Path) or
# '_space._parent._parent.' (works in live, export and compiled).
ACC = os.environ.get('XLEV_ACC', 'pspace.')
SUFFIX = {'pspace.': '', '_space._parent._parent.': 'pp'}[ACC]
FOLDER = xlbuild.BUILD / ('ft_parallel' + SUFFIX)
TAG = 'xlevp2' + SUFFIX


def build_model():
    import xlmodel
    import trial_cells
    _, params = xlbuild.case_params('cert_kink', 5000)
    m = xlmodel.build_model(params, name='XLEVP2', layouts=('L2',))
    t = m.Path.Trial
    t.formula = lambda b: None
    del t.path
    for name, f in inspect.getmembers(trial_cells, inspect.isfunction):
        if f.__module__ == 'trial_cells' and name in t.cells:
            src = inspect.getsource(f).replace('path.', ACC)
            t.cells[name].formula = src
    return m


def build():
    if any((FOLDER / (TAG + '_cy')).glob('_mx_classes*.so')):
        return
    shutil.rmtree(FOLDER, ignore_errors=True)
    FOLDER.mkdir(parents=True)
    for f in xlbuild.MODULES:
        shutil.copyfile(os.path.join(HERE, f), FOLDER / f)
    m = build_model()
    m.export(FOLDER / TAG, locked_spaces=['Data'])
    m.close()
    (FOLDER / 'sample.py').write_text(
        'import sys\nsys.setrecursionlimit(20_000)\nfrom %s import mx_model as m\n%s' % (
            TAG, xlbuild.SAMPLES['L2']))
    obj = {'return_type': 'object'}
    (FOLDER / 'spec.py').write_text(repr({'cells_param_size': {'u': 601}, 'spaces': {
        'Path': {'cells': {'unit_receipts': obj, 'unit_values': obj}}}}) + '\n')
    entry = ('import sys, threading\nsys.setrecursionlimit(20_000)\n'
             'threading.stack_size(268_435_455)\n'
             'from modelx_cython.cli import entry_point_main\n'
             "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n")
    t0 = time.perf_counter()
    with open(FOLDER / 'compile.log', 'w') as log:
        done = subprocess.run([sys.executable, '-c', entry, TAG, '--sample', 'sample.py', '--spec',
                               'spec.py', '--log-level', 'INFO'], cwd=FOLDER, stdout=log,
                              stderr=subprocess.STDOUT)
    (FOLDER / 'compile_seconds.txt').write_text('%.1f\n' % (time.perf_counter() - t0))
    if done.returncode:
        raise RuntimeError('compile failed: see %s' % (FOLDER / 'compile.log'))


def run(a):
    import resource
    sys.path.insert(0, str(FOLDER))
    m = importlib.import_module(TAG + '_cy').mx_model
    assert importlib.import_module(TAG + '_cy._mx_classes').__file__.endswith('.so')
    m._mx_collect_workers = a.workers
    strat = xlbuild.CASES[a.case][0]
    xlmon.RELEASE = a.release
    t0 = time.perf_counter()
    res = m.Path.collect(strat, a.method).individual
    out = {'meta': {'argv': sys.argv[1:], 'gil': sys._is_gil_enabled(),
                    'loadavg': os.getloadavg()},
           'result': {'total_s': time.perf_counter() - t0,
                      'peak_rss': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                      'paths': [{'k': k, 'x': r.x, 'lo': r.lo, 'nfev': r.nfev}
                                for k, r in sorted(res.items())]}}
    s = json.dumps(out, indent=1)
    if a.out:
        open(a.out, 'w').write(s)
    print(s if not a.out else 'wrote ' + a.out)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('build', 'run'))
    ap.add_argument('--workers', type=int, default=1)
    ap.add_argument('--case', default='hom')
    ap.add_argument('--method', type=int, default=2)
    ap.add_argument('--release', action='store_true')
    ap.add_argument('--out')
    a = ap.parse_args()
    build() if a.cmd == 'build' else run(a)
