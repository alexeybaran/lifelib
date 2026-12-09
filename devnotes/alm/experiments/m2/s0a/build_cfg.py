"""S0a build harness: the build of dv01_sec/compiled.py, timed phase by phase, in a configuration.

usage: build_cfg.py FOLDER [--model dv01|lite|liteA] [--book shipped|twins] [--spec full|small]
                    [--sample FILE] [--locked ESG,Market,Data,Actual] [-- compiler args ...]

Steps, as compiled.build: build_model on the book in FOLDER, export with locked Spaces, write
the spec, copy the sample, run the compiler (modelx_cython from PYTHONPATH) in FOLDER.  The
compiler entry is s0a_entry.py (compiled._ENTRY plus phase marks) and the C compiler is
timecc.sh (gcc plus one log line per call).  Writes FOLDER/s0a_build.json.
"""
import argparse
import ast
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.setrecursionlimit(20_000)

from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import compiled  # noqa
import pandas as pd  # noqa: E402

PRODUCT = compiled.PRODUCT
TWINS = 7


def prepare_book(folder, book, shocks):
    compiled.copy_inputs(folder)
    if book == 'twins':
        table = pd.read_csv(PRODUCT / 'model_point_table_sec.csv').iloc[:TWINS]
        table.to_csv(folder / 'model_point_table_sec.csv', index=False)
    if shocks:
        (folder / compiled.SHOCK_STEPS_FILE).write_text(
            'tenor_months\n' + ''.join(f'{int(s)}\n' for s in shocks.split(',')))


def small_spec(model, spec):
    """Declared ranges cut to the book: t to the book's end + 2, closes to month -1, one path,
    curve months to t + the longest tenor + 1."""
    sec = ast.literal_eval((PRODUCT / 'spec_sec.py').read_text())
    sizes = dict(sec['spaces']['Projection']['cells_param_size'])
    t = model.Data.book_projection_end() + 2
    years = int(model.Data.model_point_table()['guar_period'].max())
    tenor_count = max(60, 12 * years) + 1
    curve = t + tenor_count + 1
    for key, value in list(sizes.items()):
        if key == 't':
            sizes[key] = t
        elif isinstance(key, tuple) and key[0] == 't':
            sizes[key] = (t, value[1])
    close = (-1, 0)
    scen = (1, 2)
    out = {'spaces': {
        'ESG': {'cells_param_size': {**dict.fromkeys(('i', 'j', 'm', 'k'), curve),
                                     'scen_id': scen}},
        'Market': {'cells_param_size': {
            'maturity_month': curve, 'tenor_month': curve,
            ('tenor_month', 'forward_month'): (tenor_count, t)},
            'cells': {'rate': {'max_dense_entries': tenor_count * t}}},
        'Valuation': {'cells_param_size': {**sizes, 'k': (-1, t), 'month': close}},
    }}
    if 'Actual' in spec['spaces']:
        out['spaces']['Actual'] = {'cells_param_size': dict(sizes)}
    if 'Outer' in spec['spaces']:
        out['spaces']['Outer'] = {'cells_param_size': {
            'month': close, 'valuation_month': close, 'scen_id': scen, 'num_scenarios': scen,
            'annual_steps': 1, 'key': 2147483647}}
    return out


def main():
    argv = sys.argv[1:]
    extra = []
    if '--' in argv:
        i = argv.index('--')
        argv, extra = argv[:i], argv[i + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('folder')
    p.add_argument('--model', default='dv01')
    p.add_argument('--book', default='shipped')
    p.add_argument('--shocks', default='')
    p.add_argument('--spec', default='full')
    p.add_argument('--sample', default=str(compiled.HERE / 'sample.py'))
    p.add_argument('--locked', default='ESG,Market,Data,Actual')
    a = p.parse_args(argv)
    folder = Path(a.folder).resolve()
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    phases = folder / 's0a_phases.jsonl'
    cclog = folder / 's0a_cc.log'
    rec = {'args': vars(a), 'compiler_args': extra, 'python': sys.executable,
           'pythonpath': os.environ.get('PYTHONPATH', '')}
    import modelx
    import modelx_cython
    rec['modelx'] = modelx.__file__
    rec['modelx_cython'] = modelx_cython.__file__
    t_start = time.time()
    prepare_book(folder, a.book, a.shocks)
    t0 = time.perf_counter()
    if a.model in ('lite', 'liteA'):
        from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec_lite import (
            model as lite)
        model = lite.build_model(input_dir=folder, keep_actual=a.model == 'liteA')
    else:
        model = compiled.build_model(input_dir=None if a.book == 'shipped' else folder)
    t1 = time.perf_counter()
    try:
        locked = [s for s in a.locked.split(',') if s and s in model.spaces]
        rec['locked'] = locked
        model.export(folder / compiled.PACKAGE, locked_spaces=locked)
        t2 = time.perf_counter()
        spec = compiled.spec(model)
        for name in ('Outer', 'Actual'):
            if name not in model.spaces:
                spec['spaces'].pop(name)
        if a.spec == 'small':
            spec = small_spec(model, spec)
        (folder / 'spec.py').write_text(repr(spec) + '\n', encoding='utf-8')
        rec['cells_by_space_live'] = {n: len(s.cells) for n, s in model.spaces.items()}
    finally:
        model.close()
    t3 = time.perf_counter()
    shutil.copyfile(a.sample, folder / 'sample.py')
    env = dict(os.environ, S0A_PHASES=str(phases), S0A_CCLOG=str(cclog),
               CC=f'{HERE / "timecc.sh"} -pthread')
    with open(folder / 'compile.log', 'w') as stream:
        done = subprocess.run([sys.executable, str(HERE / 's0a_entry.py'), compiled.PACKAGE,
                               '--sample', 'sample.py', '--spec', 'spec.py', *extra],
                              cwd=folder, stdout=stream, stderr=subprocess.STDOUT, env=env)
    t4 = time.perf_counter()
    rec['returncode'] = done.returncode
    rec['seconds'] = {'build_model': t1 - t0, 'export': t2 - t1, 'spec': t3 - t2,
                      'compiler': t4 - t3, 'total': t4 - t0}
    marks = [json.loads(line) for line in phases.read_text().splitlines()] if phases.exists() else []
    ev = {}
    for m in marks:
        ev.setdefault(m['ev'], m['t'])
    cc = []
    if cclog.exists():
        for line in cclog.read_text().splitlines():
            s, e, rc, *what = line.split()
            cc.append({'start': float(s), 'end': float(e), 'rc': int(rc), 'what': ' '.join(what),
                       'seconds': float(e) - float(s)})
    rec['marks'] = ev
    rec['cc'] = cc
    if ev:
        split = {}
        if 'trace_start' in ev:
            split['startup'] = ev['trace_start'] - ev['entry_start']
            split['trace'] = ev['trace_end'] - ev['trace_start']
            split['translate'] = ev.get('compile_start', ev.get('entry_end')) - ev['trace_end']
        if 'compile_start' in ev:
            first_cc = min((c['start'] for c in cc), default=ev['compile_end'])
            last_cc = max((c['end'] for c in cc), default=ev['compile_end'])
            split['cythonize'] = first_cc - ev['compile_start']
            split['cc_wall'] = last_cc - first_cc
            split['compile_tail'] = ev['compile_end'] - last_cc
        rec['split'] = split
    pkg = folder / f'{compiled.PACKAGE}_cy'
    rec['c_lines'] = {c.name: sum(1 for _ in open(c, 'rb')) for c in sorted(pkg.glob('*.c'))}
    rec['py_lines'] = {c.name: sum(1 for _ in open(c, 'rb')) for c in sorted(pkg.glob('_mx_classes.py'))}
    adm = pkg / '_mx_admission.json'
    if adm.exists():
        by = {}
        for k in json.loads(adm.read_text()):
            cls = [x for x in k.split('.') if x.startswith('_c_')][0]
            by[cls] = by.get(cls, 0) + 1
        rec['admitted_cells'] = by
    rec['wall_start'] = t_start
    (folder / 's0a_build.json').write_text(json.dumps(rec, indent=1))
    print(json.dumps({'returncode': done.returncode, 'seconds': rec['seconds'],
                      'split': rec.get('split'), 'c_lines': rec['c_lines']}, indent=1))
    return done.returncode


if __name__ == '__main__':
    sys.exit(main())
