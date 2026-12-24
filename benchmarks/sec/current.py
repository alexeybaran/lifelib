"""Build fixed ISL reports alongside complete, unmodified SEC Python exports.

Run from a lifelib checkout with modelx-cython[live] installed. The
archived study uses its own configuration and pinned toolchain.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import numpy as np

from benchmark import PRODUCTS, loop_report


ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT.parents[1] / 'lifelib/libraries'


def settings(case):
    """Expand a report contract. Only a first-hit scan needs a separate output."""
    options = dict(case['planner'])
    months = options.pop('months')
    scan = None
    if rule := case.get('scan'):
        output = rule['output']
        scan = dict(space='Projection', planner=dict(options, months=rule['months'], quantities={output: output},
                    first_at_or_below=output, bind_monthly_inputs=[]))
    return months, options, scan


def verify(name, package, model, live, months):
    """Check the calendar and compare policy and portfolio cash flows within tolerance."""
    report = loop_report(name, package, model, verify=True)
    native = importlib.import_module(package + '._mx_prepared_loop')
    columns = list(native.QUANTITIES)
    count = len(live.Data.model_point_table())
    expected = np.zeros((count, len(columns), months), dtype=np.float64)
    for i in range(count):
        frame = live.Projection[i].result_cf()
        if list(frame.columns) != columns or list(frame.index) != list(range(len(frame))) or len(frame) > months:
            raise ValueError(f'{name} changed labels, time index or horizon for point {i}')
        values = frame.to_numpy(dtype=np.float64).T
        if not np.isfinite(values).all():
            raise ValueError(f'{name} reported non-finite values for point {i}')
        expected[i, :, :len(frame)] = values
        del live.Projection[i]
    tolerance = dict(rtol=1e-10, atol=1e-6, equal_nan=False)
    np.testing.assert_allclose(report.shipped(), expected, **tolerance)
    np.testing.assert_allclose(report.totals(count), np.sum(expected, axis=0), **tolerance)
    return dict(points=count, columns=columns, months=months, workspace_bytes=report.workspace_bytes,
                live_sha256=hashlib.sha256(expected.tobytes()).hexdigest())


def build(name, work, plan_only, reference_library=None):
    import modelx as mx
    from modelx_cython.cli import create_setup
    from modelx_cython.config import cashflow_report
    from modelx_cython.report_export import stage_exported_report

    case = PRODUCTS[name]
    product = LIBRARY / case['product']
    months, options, scan = settings(case)
    spec = ast.literal_eval((product / 'spec_sec.py').read_text(encoding='utf-8'))
    spec['prepared_loop'] = cashflow_report('Projection.result_cf', months=months, **options)
    work.mkdir(parents=True)  # A fresh directory prevents stale native imports.
    (work / 'spec.py').write_text(repr(spec) + '\n', encoding='utf-8')
    for path in product.glob('*.csv'):
        shutil.copyfile(path, work / path.name)
    package = work / (name + '_nomx')
    sys.path.insert(0, str(work))
    with closing(mx.read_model(product / name)) as live:
        live.export(package)
        model = importlib.import_module(package.name + '._mx_model').mx_model
        sources = stage_exported_report(package, model, spec, threshold=scan)
        for source in sources:
            report = source.stem.removeprefix('_mx_prepared_')
            file = '_mx_scan_plan.json' if report == 'scan' else '_mx_prepared_plan.json'
            plan = json.loads((package / file).read_text(encoding='utf-8'))
            if plan.get('scheduler') != 'isl' or plan.get('mode', 'fixed') != 'fixed':
                raise ValueError(f'{name} has no fixed ISL schedule for {report}')
        create_setup(package.name, sources, work / 'setup.py', strict_model_fp=True)
        if plan_only:
            return
        subprocess.run([sys.executable, 'setup.py', 'build_ext', '--inplace'], cwd=work, check=True)
        importlib.invalidate_caches()
        result = verify(name, package.name, type(model)(), live, months)
    if reference_library is not None:
        reference = reference_library / case['product'] / name
        expected_model = mx.read_model(reference, name=f'Reference{name}')
        with closing(expected_model):
            independent = verify(name, package.name, type(model)(), expected_model, months)
        result['independent_reference'] = dict(path=str(reference), live_sha256=independent['live_sha256'])
    (work / 'verified.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--reference-library', type=Path,
                        help='also verify against lifelib/libraries from an independent checkout')
    parser.add_argument('--plan-only', action='store_true', help='stage complete exports and plans without compiling')
    parser.add_argument('--one', choices=PRODUCTS, help=argparse.SUPPRESS)
    parser.add_argument('products', nargs='*', default=list(PRODUCTS))
    args = parser.parse_args()
    if args.jobs < 1 or len(set(args.products)) != len(args.products):
        parser.error('Use positive jobs and distinct products')
    if unknown := set(args.products) - PRODUCTS.keys():
        parser.error(f'Unknown products {sorted(unknown)}')
    output = args.output.resolve()
    reference = args.reference_library.resolve() if args.reference_library is not None else None
    if args.one:
        sys.setrecursionlimit(50_000)
        build(args.one, output / args.one, args.plan_only, reference)
        return
    output.mkdir(parents=True, exist_ok=True)

    def isolated(name):
        command = [sys.executable, __file__, '--output', str(output), '--one', name]
        if args.plan_only:
            command.append('--plan-only')
        if reference is not None:
            command.extend(['--reference-library', str(reference)])
        path = output / (name + '.log')
        with path.open('w', encoding='utf-8') as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        if result.returncode:
            raise RuntimeError(f'{name} build failed. See {path}')
        status = 'Planned' if args.plan_only else 'Verified'
        print(f'{status} {name}', flush=True)

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(isolated, args.products))


if __name__ == '__main__':
    main()
