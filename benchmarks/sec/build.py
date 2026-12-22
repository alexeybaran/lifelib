"""Build the SEC benchmark models from their repository sources."""

import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import modelx as mx
import numpy as np
from gather_gen import SETUP, generate
from sec_build import ENTRY, SAMPLE, reachable_cells

from schedule import replay_schedule

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT.parents[1] / 'lifelib/libraries'
PRODUCTS = json.loads((ROOT / 'products.json').read_text())
PLANNER_REVISION = '04ed423a047a0e8154727513223024a58da04fbe'


def run(command, work, log):
    with (work / log).open('w') as output:
        result = subprocess.run(command, cwd=work, stdout=output, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'Build failed. See {work / log}')


def export(name, product, model_path, work, planner):
    work.mkdir(parents=True)
    for path in product.glob('*.csv'):
        shutil.copyfile(path, work / path.name)
    model = mx.read_model(model_path)
    try:
        space = model.Projection
        points = len(model.Data.model_point_table())
        calls = planner['quantities']
        horizons = [int(space[i].proj_len()) for i in range(points)]
        if max(horizons) != planner['months']:
            raise ValueError(f'{name} has a different projection horizon')
        metadata = dict(name=name, quantities=list(calls), calls=calls, T=planner['months'],
                        points=points, horizons=horizons)
        result = work / 'report.json'
        result.write_text(json.dumps(metadata))
        values = np.zeros((points, len(calls), planner['months']))
        for i, horizon in enumerate(horizons):
            frame = space[i].result_cf()
            if list(frame.columns) != list(calls) or list(frame.index) != list(range(horizon)):
                raise ValueError(f'{name} report shape changed for point {i}')
            values[i, :, :horizon] = frame.to_numpy(dtype=np.float64).T
        if not np.isfinite(values).all():
            raise ValueError(f'{name} produced non-finite cash flows')
        np.save(work / 'live-values.npy', values)
        keep, _ = reachable_cells(space, result)
        for cell in sorted(set(space.cells) - keep):
            delattr(space, cell)
        model.export(work / (name + '_nomx'))
    finally:
        model.close()
    (work / 'sample.py').write_text(SAMPLE.format(
        name=name, calls=[(call[0], call[1:]) for call in planner['quantities'].values()]))
    return values


def compile_model(name, work, settings):
    (work / 'spec.py').write_text(repr(settings) + '\n')
    run([sys.executable, '-c', ENTRY, name + '_nomx', '--sample', 'sample.py', '--spec', 'spec.py'],
        work, 'compile.log')


def gather(name, work):
    path = generate(work, name, work / 'report.json')
    source = path.read_text()
    accumulate = source[source.index('def gather('):].replace('def gather(', 'cdef long long accumulate(')
    source += '\n' + accumulate.replace('] = p.', '] += p.')
    fields = (work / (name + '_nomx_cy') / '_mx_classes.pxd').read_text()
    fields = fields.split('cdef class _c_Projection(')[1].split('\ncdef class ')[0]
    reset = ['from libc.string cimport memset', '',
             'cdef void reset(_c_Projection p, long long idx):', '    p.idx = idx']
    for line in fields.splitlines():
        if '(' in line or not line.startswith('    cdef '):
            continue
        dtype, field = line.strip()[5:].rsplit(' ', 1)
        if field.startswith('_has_'):
            if '[' in dtype:
                first = '[0]' * dtype.count('[')
                reset.append(f'    memset(&p.{field}{first}, 0, sizeof(p.{field}))')
            else:
                reset.append(f'    p.{field} = False')
        elif field.startswith('_mx_loop_next_'):
            reset.append(f'    p.{field} = 0')
        elif field.startswith('_v_') and dtype == 'dict':
            reset.extend((f'    if p.{field} is not None:', f'        p.{field}.clear()'))
        elif not (dtype.startswith('public ') or (field.startswith('_v_') and f' _has_{field[3:]}' in fields)):
            raise ValueError(f'Unrecognized mutable cache field {dtype} {field}')
    path.write_text(source + '\n' + '\n'.join(reset) + '''


def totals(_c_Projection p, long long count, long long points, double[:, ::1] out):
    cdef long long idx
    for idx in range(count):
        reset(p, idx % points)
        accumulate(p, out)
''')
    run([sys.executable, '-c', SETUP, str(work)], work, 'gather.log')


def baseline_model(name, product, destination, patch):
    model = destination / name
    shutil.copytree(product / name, model)
    for csv_path in product.glob('*.csv'):
        shutil.copyfile(csv_path, destination / csv_path.name)
    projection = model / 'Projection/__init__.py'
    projection.write_text(projection.read_text().rstrip('\n') + '\n')
    with patch.open('rb') as diff:
        subprocess.run(['patch', '--reverse', '--batch', '--fuzz=0', str(projection)],
                       stdin=diff, check=True, stdout=subprocess.DEVNULL)
    return model


def build_one(name, output, reference):
    case = PRODUCTS[name]
    product = LIBRARY / case['product']
    work = output / name
    loop = work / 'loop'
    settings = ast.literal_eval((product / 'spec_sec.py').read_text())
    planner = dict(case['planner'], reference_checkout=str(reference))
    actual = export(name, product, product / name, loop, planner)
    patch = ROOT / 'baseline' / (name + '.patch')
    recursive = loop
    if patch.is_file():
        recursive = work / 'recursive'
        model = baseline_model(name, product, work / 'shipped', patch)
        expected = export(name, product, model, recursive, planner)
        np.testing.assert_array_equal(actual, expected)
        compile_model(name, recursive, settings)
    native_spec = dict(settings, prepared_loop=dict(space='Projection', planner=planner))
    compile_model(name, loop, native_spec)
    replay_schedule(name, loop, product / name, native_spec)
    package = loop / (name + '_nomx_cy')
    plan = json.loads((package / '_mx_prepared_plan.json').read_text())
    if plan.get('mode', 'fixed') != 'fixed':
        raise ValueError(f'{name} did not compile to a fixed loop')
    if name in ('ULB_UK_SEC', 'WP_UK_SEC'):
        from fund_scan import compile_scan

        compile_scan(name, loop, native_spec)
    gather(name, recursive)
    (work / 'built.json').write_text(json.dumps(dict(recursive=recursive.name, loop=loop.name)) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--one', choices=PRODUCTS, help=argparse.SUPPRESS)
    parser.add_argument('products', nargs='*', default=list(PRODUCTS))
    args = parser.parse_args()
    if unknown := set(args.products) - PRODUCTS.keys():
        parser.error(f'Unknown products {sorted(unknown)}')
    output, reference = args.output.resolve(), args.reference.resolve()
    head = subprocess.check_output(['git', '-C', str(reference), 'rev-parse', 'HEAD'], text=True).strip()
    if head != PLANNER_REVISION:
        parser.error(f'--reference must be a checkout at {PLANNER_REVISION}')
    if args.one:
        sys.setrecursionlimit(20_000)
        build_one(args.one, output, reference)
        return
    output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    flags = '-O3 -march=native -ffp-contract=off -g0 -fwrapv -fno-math-errno'
    for key, value in dict(CC='gcc', CXX='g++', CFLAGS=flags, CXXFLAGS=flags,
                           OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1').items():
        env.setdefault(key, value)

    def build(name):
        # Keep imports and exported model names isolated by process.
        log_path = output / (name + '.log')
        with log_path.open('w') as log:
            result = subprocess.run([sys.executable, __file__, '--output', str(output),
                                     '--reference', str(reference), '--one', name],
                                    stdout=log, stderr=subprocess.STDOUT, env=env)
        if result.returncode:
            raise RuntimeError(f'{name} build failed. See {log_path}')
        print(f'Built {name}', flush=True)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(build, args.products))


if __name__ == '__main__':
    main()
