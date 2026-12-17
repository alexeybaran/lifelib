"""Reconcile build, process, memory and pass measurements without running a worker."""
import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

import manifest
from performance import passes

HERE = Path(__file__).resolve().parent
KEYS = ('route', 'case', 'mode', 'side')
BUILD = ('read_model_s', 'export_s', 'copy_inputs_s', 'mx2cy_s', 'mx2cy_build_s',
         'gather_build_s', 'total_build_s', 'peak_rss_build_mb', 'projection_cells_built',
         'projection_cells_full')


def digest(data):
    return sha256(data).hexdigest()


def key(row):
    return tuple(row[k] for k in KEYS)


def entries(path):
    with path.open('rb') as stream:
        for index, line in enumerate(stream, 1):
            yield index, digest(line.rstrip(b'\r\n')), json.loads(line)


def verified(evidence, table):
    """Preserve the exact per-record identity used in portfolio.csv."""
    with table.open() as stream:
        expected = list(csv.DictReader(stream))
    specs = [dict(s, side=side) for s in manifest.timing if s['workers'] == 1 for side in 'HF']
    for spec, row, (line, receipt, raw) in zip(specs, expected, entries(evidence), strict=True):
        report = raw['report']
        fields = spec['fields']
        count, months = {'myga': (14, 495), 'ulsg': (9, 757), 'va': (23, 735)}[spec['product']]
        if not (key(row) == key(spec) == key(raw) and row['status'] == 'pass'
                and row['receipt'] == receipt and row['artifact'] == report['artifact']
                and spec['case'] == report['case'] and int(row['fields']) == fields
                and int(row['values']) == report['checked']['values'] == count * months * fields
                and not report['checked']['strict_errors']):
            raise ValueError(f'portfolio mismatch at {line}')
        yield spec, report, line, receipt


def extract_builds(root, verified_rows, out):
    """Copy only measured fields, retaining the raw source hash and compiled worker ID."""
    results = []
    for spec, report, _, _ in verified_rows:
        if spec['route'] != 'P' or spec['mode'] != 'recursive':
            continue
        work = root/'mx2cy'/spec['case']/spec['side']
        identity = (work/'identity.json').read_bytes()
        if digest(identity) != report['artifact']:
            raise ValueError(f'wrong compiled build in {work}')
        for name, expected in json.loads(identity).items():
            with (work/name).open('rb') as stream:
                h = sha256()
                for part in iter(lambda: stream.read(1024 * 1024), b''):
                    h.update(part)
                if h.hexdigest() != expected:
                    raise ValueError(f'changed artifact {name}')
        folder = {'myga': 'myga', 'ulsg': 'unseen', 'va': 'va'}[spec['product']]
        path = work/'build'/folder/'build_record.json'
        data = path.read_bytes()
        info = json.loads(data)
        measurements = {k: info[k] for k in BUILD if k in info}
        if 'total_build_s' not in measurements or measurements['total_build_s'] <= 0:
            raise ValueError(f'incomplete build record {path}')
        results.append(dict(zip(KEYS, key(spec)), artifact=report['artifact'],
                            origin=str(path.relative_to(root)), sha256=digest(data),
                            measurements=measurements))
    out.write_text(''.join(json.dumps(row, sort_keys=True, allow_nan=False)+'\n' for row in results))


def measurements(spec, report, line, receipt, phase, block=None, build=None):
    k = key(spec)
    stamp = report.get('stamp', {})
    if stamp and stamp.get('exit') != 0:
        raise ValueError(f'failed process {k}')
    usage = stamp.get('usage', {})
    worker = report.get('worker', report.get('timing', {}))
    count = report.get('workers', worker.get('workers', worker.get('threads')))
    if count is not None and count != spec['workers']:
        raise ValueError(f'worker mismatch {k}')
    if 'pids' in report and len(set(report['pids'])) != spec['workers']:
        raise ValueError(f'process count mismatch {k}')
    times = passes(report).tolist() if 'runs_s' in report else []
    if report['checked']['strict_errors'] or report['case'] != spec['case']:
        raise ValueError(f'wrong case or unchecked output {k}')
    native = report.get('build') or {}
    fields = dict(phase=phase, block=block, **dict(zip(KEYS, k)), product=spec['product'],
                  fields=spec['fields'], workers_requested=spec['workers'], workers_reported=count,
                  distinct_pids=len(set(report['pids'])) if 'pids' in report else None,
                  policies=spec['policies'] if phase != 'shipped' else
                  {'myga': 14, 'ulsg': 9, 'va': 23}[spec['product']],
                  artifact=report['artifact'], output=report['checked']['output_sha256'],
                  raw_line=line, receipt=receipt, build_receipt=None,
                  generate_s=native.get('generate_s'), compile_s=native.get('compile_s'),
                  link_s=native.get('link_s'), native_build_s=native.get('build_s'),
                  **{field: None for field in BUILD},
                  invocation_wall_s=stamp.get('wall_s'), child_wall_s=usage.get('wall_s'),
                  child_user_s=usage.get('user_s'), child_system_s=usage.get('system_s'),
                  child_peak_kib=usage.get('peak_kib'), worker_peak_mb=worker.get('peak_rss_mb'),
                  worker_process_s=worker.get('process_s'), load_inputs_s=worker.get('load_inputs_s'),
                  first_run_s=worker.get('first_run_s', worker.get('warmup_s', worker.get('run'))),
                  jit_during_warmup_s=worker.get('compile_s') if spec['route'] == 'J' else None,
                  warm_first_s=times[0] if times else None, warm_best_s=min(times) if times else None,
                  warm_median_s=median(times) if times else None)
    if build:
        if build['artifact'] != report['artifact'] or key(build) != k:
            raise ValueError(f'build receipt mismatch {k}')
        fields.update({name: build['measurements'].get(name) for name in BUILD})
        fields['build_receipt'] = build['sha256']
    for name, value in fields.items():
        if name.endswith(('_s', '_mb', '_kib')) and value is not None:
            if not math.isfinite(value) or value < 0:
                raise ValueError(f'invalid {name} for {k}')
    return fields


def collect(rows, builds=None, timings=None):
    build_rows = {}
    if builds:
        for _, _, row in entries(builds):
            if key(row) in build_rows:
                raise ValueError('duplicate build')
            build_rows[key(row)] = row
    artifacts = {}
    for spec, report, line, receipt in rows:
        k = key(spec)
        artifacts[k] = report['artifact']
        b = build_rows.pop(k) if builds and k[0] == 'P' and k[2] == 'recursive' else None
        yield measurements(spec, report, line, receipt, 'shipped', build=b)
    if build_rows:
        raise ValueError('unmatched build evidence')
    if timings is None:
        return
    specs = {(s['route'], s['case'], s['mode'], s['workers']): s for s in manifest.timing}
    seen = set()
    for line, receipt, pair in entries(timings):
        sig = (pair['route'], pair['case'], pair['mode'], pair['workers'])
        spec = specs[sig]
        if (pair['phase'] not in ('screen', 'confirm') or any(pair[k] != v for k, v in spec.items())
                or (sig, pair['block']) in seen):
            raise ValueError(f'inconsistent pair {line}')
        seen.add((sig, pair['block']))
        for side in 'HF':
            record = pair[side]
            row = dict(spec, side=side)
            if artifacts[key(row)] != record['artifact'] or 'runs_s' not in record:
                raise ValueError(f'unmatched pair {line}')
            yield measurements(row, record, line, receipt, pair['phase'], block=pair['block'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, default=HERE/'evidence/portfolio.jsonl')
    parser.add_argument('--table', type=Path, default=HERE/'portfolio.csv')
    parser.add_argument('--builds', type=Path, help='compact compiled Python build receipts')
    parser.add_argument('--extract', type=Path, help='refresh --builds from a validated scratch root')
    parser.add_argument('--timings', type=Path, help='one screen-pairs.jsonl or confirmation.jsonl')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    baseline = list(verified(args.evidence, args.table))
    if args.extract:
        if not args.builds:
            parser.error('--extract requires --builds')
        extract_builds(args.extract, baseline, args.builds)
    data = list(collect(baseline, args.builds, args.timings))
    with args.out.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(data)
    print(f'{len(baseline)} shipped checks and {len(data)-len(baseline)} timing sides')


if __name__ == '__main__':
    main()
