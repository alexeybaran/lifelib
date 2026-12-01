"""Export and compile the X-SBA model into /home/user/alm_build/x-sba (never into the repo).

    python build.py export  --case cert_kink --n-bonds 5000
    python build.py compile --case cert_kink --n-bonds 5000     # mx2cy with sample + spec
"""
import argparse
import hashlib
import importlib
import json
import pathlib
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
BUILD = pathlib.Path('/home/user/alm_build/x-sba')
sys.path.insert(0, str(HERE))

import sbadata  # noqa: E402

CASES = {
    # name: (strategy code, parameter overrides)
    'cert_lin': (0, {'cost': 0.0, 'buffer': 0.0}),
    'cert_kink': (0, {'cost': 0.002, 'buffer': 1.0e7}),
    'lots': (2, {'cost': 0.01, 'buffer': 0.0, 'lot': 'avg'}),
    'hom': (1, {'cost': 0.002, 'buffer': 1.0e7}),
    'hom0': (1, {'cost': 0.0, 'spr_min': 0.0, 'spr_max': 0.0, 'reinv_spread': 0.0,
                 'default_cost_ratio': 0.0}),
    # R1 S3: sales required to keep the allocation within duration limits (annual check)
    'hom_rebal': (1, {'cost': 0.002, 'buffer': 1.0e7, 'rebal_band': 1.0}),
    'cert_rebal': (0, {'cost': 0.002, 'buffer': 1.0e7, 'rebal_band': 1.0}),
    # R1 G5: annual trade/test step instead of monthly
    'cert_kink_annual': (0, {'cost': 0.002, 'buffer': 1.0e7, 'step': 12}),
    'hom_annual': (1, {'cost': 0.002, 'buffer': 1.0e7, 'step': 12}),
}
MODULES = ('sbakernels.py', 'sbadata.py', 'solverlib.py')


def case_params(case, n_bonds):
    strat, over = CASES[case]
    p = dict(over, n_bonds=n_bonds)
    if p.get('lot') == 'avg':
        p['lot'] = sbadata.PARAMS['total_face'] / n_bonds
    return strat, p


def tag_of(params, variants):
    """Build tag: parameters, variants and the model sources (a code change is a new build)."""
    h = hashlib.sha1(json.dumps([sorted(params.items()), list(variants)], default=str).encode())
    for f in sorted(HERE.glob('cells/*.py')) + [HERE / 'sbamodel.py'] + [HERE / m for m in MODULES]:
        h.update(f.read_bytes())
    return 'xsba_' + h.hexdigest()[:8]


def export(params, variants=('E2', 'H')):
    """Export once per (params, variants); returns (folder, package name)."""
    import sbamodel
    tag = tag_of(params, variants)
    folder = BUILD / 'export' / tag
    if (folder / tag / '__init__.py').exists():
        return folder, tag
    folder.mkdir(parents=True, exist_ok=True)
    for f in MODULES:
        shutil.copyfile(HERE / f, folder / f)
    m = sbamodel.build_model(params, name='XSBA', variants=variants)
    try:
        m.export(folder / tag)
    finally:
        m.close()
    (folder / 'params.json').write_text(json.dumps(params, indent=1))
    return folder, tag


SAMPLE = '''
import sys
sys.setrecursionlimit(20_000)
from {pkg} import mx_model as m
# Kept small: the type tracer holds on to traced values, and the shared machine is short of
# memory (a 2-path, 34-trial sample was OOM-killed at 2.4 GB).
m.Path.solve_rtol = 0.05
k = 2
p = m.Path[k]
pv = p.pv_liab()
for strat in (0, 1, 2):
    for f in (0.0, 1.0):
        s = m.Trial.collect(k, f * pv, strat).sum
        s.min_liq, s.min_dliq, s.min_cash, s.borrow_months, s.end_value
t = m.Trial[k, 0.95 * pv, 0, 0]
t.min_liq(), t.min_dliq(), t.min_cash(), t.borrow_months(), t.end_value()
p.solve(0, 0)
p.solve(1, 2)
'''


def compile_(params, python=sys.executable):
    """Export (variants: Data, Path, Trial only) and run mx2cy on it.  Returns (folder, pkg)."""
    src, tag = export(params, variants=())
    folder = BUILD / 'compiled' / (tag + '_' + pathlib.Path(python).parent.parent.name)
    if any((folder / (tag + '_cy')).glob('_mx_classes*.so')):
        return folder, tag + '_cy'
    if folder.exists():
        shutil.rmtree(folder)
    shutil.copytree(src, folder)
    (folder / 'sample.py').write_text(SAMPLE.format(pkg=tag))
    T = sbadata.PARAMS['T']
    # unit_receipts / unit_values rows are handed to the NumPy kernels: without the override
    # the compiler types them const double[:, :] and a row becomes a Cython memoryview,
    # which the kernel's fancy indexing rejects (results/compiled_memoryview_row_error.txt).
    obj = {'return_type': 'object'}
    (folder / 'spec.py').write_text(repr({
        'cells_param_size': {'u': T + 1},
        'spaces': {'Path': {'cells': {'unit_receipts': obj, 'unit_values': obj}}}}) + '\n')
    entry = ('import sys, threading\nsys.setrecursionlimit(20_000)\n'
             'threading.stack_size(268_435_455)\n'
             'from modelx_cython.cli import entry_point_main\n'
             "sys.argv[0] = 'modelx_cython'\nentry_point_main()\n")
    t0 = time.perf_counter()
    with open(folder / 'compile.log', 'w') as log:
        done = subprocess.run([python, '-c', entry, tag, '--sample', 'sample.py', '--spec',
                               'spec.py', '--log-level', 'INFO'],
                              cwd=folder, stdout=log, stderr=subprocess.STDOUT)
    (folder / 'compile_seconds.txt').write_text('%.1f\n' % (time.perf_counter() - t0))
    if done.returncode:
        raise RuntimeError('mx2cy exited with %d; see %s' % (done.returncode,
                                                             folder / 'compile.log'))
    return folder, tag + '_cy'


def load(runtime, params):
    """The model in one runtime: 'live', 'export' or 'compiled'."""
    if runtime == 'live':
        import sbamodel
        return sbamodel.build_model(params)
    if runtime == 'export':
        folder, pkg = export(params)
    elif runtime == 'compiled':
        folder, pkg = compile_(params)
    else:
        raise ValueError(runtime)
    sys.path.insert(0, str(folder))
    mod = importlib.import_module(pkg)
    if runtime == 'compiled':
        cls = importlib.import_module(pkg + '._mx_classes')
        if not cls.__file__.endswith('.so'):
            raise RuntimeError('compiled package imported without its extension')
    return mod.mx_model


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('what', choices=('export', 'compile'))
    ap.add_argument('--case', default='cert_kink')
    ap.add_argument('--n-bonds', type=int, default=5000)
    a = ap.parse_args()
    _, params = case_params(a.case, a.n_bonds)
    print(export(params) if a.what == 'export' else compile_(params))
