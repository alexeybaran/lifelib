"""Export and compile the X-LEVELS models into /home/user/alm_build/p-child/xlevels (never into the repo).

    python xlbuild.py export  --layouts L2 --case cert_kink --n-bonds 5000
    python xlbuild.py compile --layouts L2 --case cert_kink --n-bonds 5000 [--python FT]

One package per (layouts, params, paths, sweep, dates); the model sources are hashed into the tag.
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
import os
BUILD = pathlib.Path(os.environ.get('XL_BUILD', '/home/user/alm_build/p-child/xlevels'))
sys.path.insert(0, str(HERE))

import sbadata  # noqa: E402

CASES = {
    'cert_kink': (0, {'cost': 0.002, 'buffer': 1.0e7}),
    'hom': (1, {'cost': 0.002, 'buffer': 1.0e7}),
}
MODULES = ('sbakernels.py', 'sbadata.py', 'solverlib.py', 'xlmon.py')


def case_params(case, n_bonds):
    strat, over = CASES[case]
    return strat, dict(over, n_bonds=n_bonds)


def tag_of(kw):
    h = hashlib.sha1(json.dumps(kw, sort_keys=True, default=str).encode())
    for f in sorted(HERE.glob('cells/*.py')) + [HERE / 'xlmodel.py'] + [HERE / m for m in MODULES]:
        h.update(f.read_bytes())
    return 'xlev_' + h.hexdigest()[:8]


def model_kw(params, layouts, paths=None, sweep=40, dates=(0,)):
    return {'params': params, 'layouts': tuple(layouts), 'paths': paths, 'sweep': sweep,
            'dates': tuple(dates)}


def export(kw, locked=()):
    import xlmodel
    tag = tag_of({**kw, 'locked': list(locked)})
    folder = BUILD / 'export' / tag
    if (folder / tag / '__init__.py').exists():
        return folder, tag
    folder.mkdir(parents=True, exist_ok=True)
    for f in MODULES:
        shutil.copyfile(HERE / f, folder / f)
    m = xlmodel.build_model(kw['params'], name='XLEV', layouts=kw['layouts'], paths=kw['paths'],
                            sweep=kw['sweep'], dates=kw['dates'])
    try:
        if locked:
            m.export(folder / tag, locked_spaces=list(locked))
        else:
            m.export(folder / tag)
    finally:
        m.close()
    (folder / 'kw.json').write_text(json.dumps(kw, indent=1, default=str))
    return folder, tag


SAMPLES = {
    # Kept small: the type tracer holds on to traced values (a first sample with 4 collects
    # reached 10 GB on 3.14t and was killed).
    'L2': '''
m.Path.solve_rtol = 0.3
m.Path.path_ids = (2,)
m.Path.collect(0, 2)
p = m.Path[2, 1, 0]
t = p.Trial[0.95 * p.pv_liab()]
t.min_liq(), t.min_dliq(), t.min_cash(), t.borrow_months(), t.end_value()
''',
    'L5': '''
m.PathK.solve_rtol = 0.3
m.PathK.path_ids = (2,)
m.PathK.collect(0, 2)
p = m.PathK[2, 1, 0]
p.Trial.collect(0.95 * p.pv_liab())
''',
    'V3': '''
m.Val.Path.solve_rtol = 0.3
m.Val.path_ids = (2,)
m.Val.collect(0, 2)
''',
}


def compile_(kw, python=sys.executable, locked=()):
    src, tag = export(kw, locked=locked)
    folder = BUILD / 'compiled' / (tag + '_' + pathlib.Path(python).parent.parent.name)
    if any((folder / (tag + '_cy')).glob('_mx_classes*.so')):
        return folder, tag + '_cy'
    if folder.exists():
        shutil.rmtree(folder)
    shutil.copytree(src, folder)
    body = ''.join(SAMPLES[l] for l in kw['layouts'] if l in SAMPLES)
    (folder / 'sample.py').write_text(
        'import sys\nsys.setrecursionlimit(20_000)\nfrom %s import mx_model as m\n%s' % (tag, body))
    T = sbadata.PARAMS['T']
    obj = {'return_type': 'object'}
    pathspec = {'cells': {'unit_receipts': obj, 'unit_values': obj}}
    spaces = {}
    if 'L2' in kw['layouts']:
        spaces['Path'] = pathspec
    if 'L5' in kw['layouts']:
        spaces['PathK'] = pathspec
    if 'V3' in kw['layouts']:
        spaces['Val'] = {'spaces': {'Path': pathspec}}
    (folder / 'spec.py').write_text(repr({'cells_param_size': {'u': T + 1},
                                          'spaces': spaces}) + '\n')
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


def load(runtime, kw, locked=()):
    if runtime == 'live':
        import xlmodel
        return xlmodel.build_model(kw['params'], layouts=kw['layouts'], paths=kw['paths'],
                                   sweep=kw['sweep'], dates=kw['dates'])
    if runtime == 'export':
        folder, pkg = export(kw, locked=locked)
    elif runtime == 'compiled':
        folder, pkg = compile_(kw, locked=locked)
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
    ap.add_argument('--layouts', default='L2')
    ap.add_argument('--case', default='cert_kink')
    ap.add_argument('--n-bonds', type=int, default=5000)
    ap.add_argument('--locked', default='')
    a = ap.parse_args()
    _, params = case_params(a.case, a.n_bonds)
    kw = model_kw(params, a.layouts.split(','))
    locked = tuple(x for x in a.locked.split(',') if x)
    print(export(kw, locked) if a.what == 'export' else compile_(kw, locked=locked))
