"""Compare recursive and native-loop reports from the SEC benchmark builds."""

import argparse
import csv
import importlib
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys
from time import perf_counter

import numpy as np
import pandas  # noqa: F401  # Import pandas before timing, as in the original campaign.

from fund_scan import bound_fund_dates

PRODUCTS = json.loads(Path(__file__).with_name('products.json').read_text())


def stage(work, name, copies):
    source = work / 'loop'
    book = work / 'books' / str(copies)
    book.mkdir(parents=True, exist_ok=True)
    model = name + '_nomx'
    with (source / 'model_point_table_sec.csv').open(newline='', encoding='utf-8-sig') as stream:
        ids = {int(row['point_id']) for row in csv.DictReader(stream)}
    stride = max(ids) - min(ids) + 1
    for path in sorted(source.glob('*.csv')):
        dst = book / path.name
        with path.open(newline='', encoding='utf-8-sig') as stream:
            reader = csv.DictReader(stream)
            if path.name.endswith('_sec.csv') and 'point_id' in reader.fieldnames:
                rows = list(reader)
                if not {int(row['point_id']) for row in rows} <= ids:
                    raise ValueError(f'{path} refers to an unknown point')
                with dst.open('w', encoding='utf-8', newline='') as output:
                    writer = csv.DictWriter(output, reader.fieldnames, lineterminator='\n')
                    writer.writeheader()
                    for i in range(copies):
                        for row in rows:
                            new = dict(row, point_id=int(row['point_id']) + i * stride)
                            if i and new.get('policy_id'):
                                new['policy_id'] += f'-copy{i}'
                            writer.writerow(new)
            elif not dst.exists():
                dst.symlink_to(path)
    if not (book / model).exists():
        (book / model).symlink_to(source / model, target_is_directory=True)
    expected = np.load(source / 'live-values.npy')
    if len(expected) != len(ids):
        raise ValueError(f'{name} model point count differs from its live report')
    totals = np.zeros(expected.shape[1:], dtype=np.float64)
    for _ in range(copies):
        for policy in expected:
            totals += policy
    np.save(book / 'expected.npy', totals)
    (book / 'book.json').write_text(json.dumps(dict(count=len(ids)*copies, shape=totals.shape)))
    return book


def load(build, name, book):
    sys.path.insert(0, str(build))
    package = name + '_nomx_cy'
    module = importlib.import_module(package + '._mx_model')
    model = getattr(module, '_c_' + name)()
    model.path = book / (name + '_nomx')
    return package, model


def loop_report(name, package, model, verify=False):
    native = importlib.import_module(package + '._mx_prepared_loop')
    if name in ('ULB_UK_SEC', 'WP_UK_SEC'):
        dates = bound_fund_dates(name, package, model)
        if verify:
            cell = 'proj_len' if name == 'ULB_UK_SEC' else 'fund_exhaust_mth'
            expected = [getattr(model.Projection[i], cell)() for i in range(len(dates))]
            np.testing.assert_array_equal(dates, expected)
        return native.PreparedLoop(model.Projection, dates)
    return native.PreparedLoop(model.Projection)


def same_recursive(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-6)
    np.testing.assert_array_equal(actual[expected == 0], expected[expected == 0])


def worker(name, route, build, book, verify):
    meta = json.loads((book / 'book.json').read_text())
    count = meta['count']
    start = perf_counter()
    package, model = load(build, name, book)
    if route == 'loop':
        report = loop_report(name, package, model, verify)
        prepared = perf_counter()
        actual = report.totals(count)
    else:
        gather = importlib.import_module('sec_gather')
        projection = model.Projection[0]
        prepared = perf_counter()
        actual = np.zeros(meta['shape'], dtype=np.float64)
        gather.totals(projection, count, count, actual)
    finish = perf_counter()
    expected = np.load(book / 'expected.npy')
    if len(model.Data.model_point_table()) != count:
        raise ValueError(f'{name} did not read {count} model points')
    if route == 'loop':
        np.testing.assert_array_equal(actual, expected)
    else:
        same_recursive(actual, expected)
    if verify:
        live = np.load(build / 'live-values.npy')
        if route == 'loop':
            np.testing.assert_array_equal(report.shipped(), live)
        else:
            # The compiled gather reuses an item and advances its policy index.
            _, model = load(build, name, book)
            individual = np.zeros_like(live)
            for row in range(count):
                gather.gather(model.Projection[row], individual[row])
            same_recursive(individual, live)
    print(json.dumps(dict(policies=count, total_s=finish-start, preparation_s=prepared-start,
                          projection_s=finish-prepared, max_abs_error=float(np.max(np.abs(actual-expected))))))


def benchmark(name, output, copies, repeats, verify):
    work = output / name
    builds = json.loads((work / 'built.json').read_text())
    book = stage(work, name, copies)
    samples = []
    env = dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1')
    for i in range(repeats):
        order = ('recursive', 'loop') if i % 2 == 0 else ('loop', 'recursive')
        samples.append({route: json.loads(subprocess.check_output([
            sys.executable, __file__, 'worker', name, route, str(work / builds[route]), str(book),
            str(int(verify))], text=True, env=env)) for route in order})
    count = samples[0]['loop']['policies']
    speed = {route: count / median(p[route]['total_s'] for p in samples) for route in builds}
    ratio = median(p['recursive']['total_s']/p['loop']['total_s'] for p in samples)
    return dict(policies=count, policies_per_second=speed, speedup=ratio, samples=samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--verify', action='store_true', help='check each shipped policy and both aggregates')
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--copies', type=int, help='override the published portfolio sizes')
    parser.add_argument('products', nargs='*', default=list(PRODUCTS))
    args = parser.parse_args()
    if unknown := set(args.products) - PRODUCTS.keys():
        parser.error(f'Unknown products {sorted(unknown)}')
    if args.repeats < 1 or (args.copies is not None and args.copies < 1):
        parser.error('Repeats and copies must be positive')
    if args.verify and args.copies not in (None, 1):
        parser.error('Individual verification uses one copy of the shipped book')
    if not args.verify and len(os.sched_getaffinity(0)) != 1:
        parser.error('Pin the timed run to one CPU using taskset -c CPU')
    output = args.output.resolve()
    evidence = {}
    for name in args.products:
        copies = 1 if args.verify else (args.copies or PRODUCTS[name]['copies'])
        record = benchmark(name, output, copies, 1 if args.verify else args.repeats, args.verify)
        evidence[name] = record
        path = output / ('verification.json' if args.verify else 'timings.json')
        path.write_text(json.dumps(evidence, indent=2) + '\n')
        outcome = 'verified' if args.verify else f"{record['speedup']:.2f}×"
        print(f'{name:19} {outcome}', flush=True)


if __name__ == '__main__':
    if sys.argv[1:2] == ['worker']:
        sys.setrecursionlimit(20_000)
        _, _, name, route, build, book, verify = sys.argv
        worker(name, route, Path(build), Path(book), bool(int(verify)))
    else:
        main()
