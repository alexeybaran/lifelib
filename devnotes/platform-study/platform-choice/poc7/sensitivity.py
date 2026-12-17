"""Recompute pass and process sensitivity from a wide_screen diagnostic journal."""
import argparse
import hashlib
import json
import math
from pathlib import Path
from statistics import median, quantiles

import wide_screen
from independent_audit import parse, require


def number(value, field):
    require(type(value) in (float, int) and math.isfinite(value) and value >= 0, field)
    return value


def measurement(row, side):
    result = row[side]
    stamp = result['stamp']
    worker = result.get('worker', result.get('timing', {}))
    runs = result['runs_s']
    require(all(type(s) in (float, int) for s in runs) and worker.get('runs_s', runs) == runs,
            'worker pass drift')
    for key in ('policies', 'n_projection_items', 'n'):
        require(worker.get(key, row['policies']) == row['policies'], 'policy count drift')
    for key in ('threads', 'workers'):
        require(worker.get(key, row['workers']) == row['workers'], 'worker count drift')
    for field in ('best_s', 'warm_run_s'):
        if field in worker:
            require(math.isclose(worker[field], min(runs), rel_tol=0, abs_tol=1e-8), 'wrong warm minimum')
    require(result['case'] == row['case'] and result.get('side', side) == side and
            result.get('mode', row['mode']) == row['mode'], 'wrong side, case or mode')
    require(result['checked']['output_sha256'] == result['verified_output'], 'unbound output')
    wall = number(stamp['wall_s'], 'process wall time')
    measured = sum(runs)
    require(wall >= measured, 'passes longer than invocation')
    usage = stamp.get('usage') or {}
    times = {key: number(worker[key], key) for key in
             ('load_inputs_s', 'compile_s', 'first_run_s', 'warmup_s') if worker.get(key) is not None}
    resources = {key: number(usage[key], key) for key in ('peak_kib','user_s','system_s','wall_s')
                 if usage.get(key) is not None}
    return dict(artifact=result['artifact'], start=number(stamp['start_unix'], 'start'),
                runs_s=runs, policies_per_s=[row['policies']/s for s in runs],
                relative_range=(max(runs)-min(runs))/median(runs), wall_s=wall,
                measured_s=measured, outside_passes_s=wall-measured, worker_times=times,
                usage=resources, strict_errors=result['checked']['strict_errors'])


def rates(row):
    """Use corresponding reductions on the two sides. Keep the paired ratio before grouping."""
    best = wide_screen.verify(row)
    require(type(row['block']) is int and row['block'] >= 0, 'invalid block')
    if row['route'] == 'C' and row['mode'] == 'cpu':
        require(not any(c['fallbacks'] for c in row['F']['worker']['handover']), 'schedule fallback')
    require(row['phase'] == 'diagnostic' and row['order'] == ('HF','FH')[row['block'] % 2],
            'expected diagnostic block order')
    pair = {side: measurement(row, side) for side in 'HF'}
    a, b = (pair[s] for s in row['order'])
    require(a['start'] + a['wall_s'] <= b['start'], 'overlap or reversed pair')
    h, f = (pair[s]['runs_s'] for s in 'HF')
    pair.update(block=row['block'], order=row['order'], best=best, first=h[0]/f[0],
                middle=median(h)/median(f), recoveries=row.get('recoveries'))
    return pair


def summary(pairs):
    best = [p['best'] for p in pairs]
    out = {k: median(p[k] for p in pairs) for k in ('best','first','middle')}
    out['orders'] = {order: median(p['best'] for p in pairs if p['order'] == order)
                     for order in sorted({p['order'] for p in pairs})}
    out['quartiles'] = quantiles(best, n=4, method='inclusive')[::2] if len(best) > 1 else None
    out['at_least_one'] = sum(x >= 1 for x in best)
    out['reversal'] = min(out[k] for k in ('best','first','middle')) < 1 <= max(
        out[k] for k in ('best','first','middle'))
    return out


def analyze(path):
    groups, failed, launches = {}, [], set()
    for line, raw in enumerate(path.read_bytes().splitlines(), 1):
        row = parse(raw)
        require(row['phase'] == 'diagnostic' and row['qualified'] is False,
                ('expected wide_screen diagnostic journal', line))
        if 'error' in row:
            require(bool(row['error']), 'empty failure reason')
            failed.append(line)
            continue
        p = rates(row)
        for side in 'HF':
            stamp = row[side]['stamp']
            launch = (p[side]['start'], tuple(stamp['command']))
            require(launch not in launches, ('repeated process', line))
            launches.add(launch)
        p.update(line=line, receipt=hashlib.sha256(raw).hexdigest())
        settings = [row[s]['stamp']['settings'] for s in 'HF']
        jit = 'release' if settings[1].get('DOTNET_TC_QuickJitForLoops') == '0' else 'default'
        identity = {k: row.get(k) for k in ('variant','commit','host','case','route','mode','workers','source')}
        identity.update(control=p['H']['artifact'], candidate=p['F']['artifact'], jit=jit,
                        settings_sha256=hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest())
        key = json.dumps(identity, sort_keys=True)
        group = groups.setdefault(key, dict(identity=identity, pairs=[]))
        group['pairs'].append(p)
    require(groups or failed, 'empty journal')
    for group in groups.values():
        group.update(summary(group['pairs']))
    return dict(qualified=False, failed_lines=failed, groups=list(groups.values()))


def render(report):
    variants = sorted({g['identity']['variant'] for g in report['groups']})
    lines = ['# Sensitivity to pass selection', '', 'Journal variants — ' + (', '.join(variants) or 'none') + '.', '',
             'These are development observations. Each group uses one revision, worker count, pair of '
             'artifacts and settings. Recovery divides H seconds by F seconds within each pair, then '
             'takes the median across pairs. First uses the first measured pass after warmup. Middle '
             'uses the median of three passes on each side. Best uses the minimum on each side.', '',
             '“Changes side” marks results that reach 100% under only some pass choices. Quartiles use '
             'linear interpolation between observed paired best ratios. Single pairs have no '
             'between-pair spread estimate. Order columns show median best ratios. These sparse '
             'samples cannot establish parity, order independence or confidence intervals.', '',
             '| Group | Revision | Route | Mode | W | JIT | F digest | Pairs ≥100% | Best | First | Middle | Changes side | Q1–Q3 | HF | FH |',
             '|---|---|---|---|---:|---|---|---:|---:|---:|---:|---|---|---:|---:|']
    def percent(x):
        return '—' if x is None else f'{x:.2%}'
    def seconds(x):
        return '—' if x is None else f'{x:.4f}'
    details, times = [], []
    for i, g in enumerate(report['groups'], 1):
        a = g['identity']
        quartiles = '–'.join(map(percent, g['quartiles'])) if g['quartiles'] else '—'
        lines.append(f"| {i} | {a['case']} | {a['route']} | {a['mode']} | {a['workers']} | {a['jit']} | "
                     f"{a['candidate'][:12]} | {g['at_least_one']}/{len(g['pairs'])} | "
                     f"{percent(g['best'])} | {percent(g['first'])} | {percent(g['middle'])} | "
                     f"{'yes' if g['reversal'] else 'no'} | {quartiles} | "
                     f"{percent(g['orders'].get('HF'))} | {percent(g['orders'].get('FH'))} |")
        for p in g['pairs']:
            rates = [' / '.join(f'{x:.1f}' for x in p[s]['policies_per_s']) for s in 'HF']
            details.append(f"| {i} | {p['line']} | {p['block']} {p['order']} | {percent(p['best'])} | "
                           f"{percent(p['first'])} | {percent(p['middle'])} | {rates[0]} | {rates[1]} | "
                           f"{percent(p['H']['relative_range'])} | {percent(p['F']['relative_range'])} | "
                           f"{p['H']['strict_errors']} / {p['F']['strict_errors']} | "
                           f"{p['recoveries'] if p['recoveries'] is not None else '—'} |")
            for s in p['order']:
                t = p[s]
                cols = [t['wall_s'], t['measured_s'], t['outside_passes_s']]
                cols += [t['worker_times'].get(k) for k in ('load_inputs_s','compile_s','first_run_s','warmup_s')]
                cols += [t['usage'].get(k) for k in ('user_s','system_s')]
                times.append(f"| {i} | {p['line']} | {s} | " + ' | '.join(map(seconds, cols)) +
                             f" | {t['usage'].get('peak_kib','—')} |")
    lines += ['', '## Individual pairs', '',
              'Line numbers refer to the input JSONL. Rates give policies per second in measured '
              'pass order. Spread is the range divided by the median within those three passes. '
              'Strict counts are recorded aggregate deviations. Recoveries are reported Julia '
              'worker events. A dash means unavailable.', '',
              '| Group | Line | Block | Best | First | Middle | H policies/s | F policies/s | H spread | F spread | Strict H / F | Recoveries |',
              '|---|---:|---|---:|---:|---:|---|---|---:|---:|---|---:|', *details, '',
              '## Process observations', '',
              'Times are seconds. Outside is invocation wall time less the three measured passes. '
              'It includes warmup and any setup, startup, validation or I/O inside that invocation. '
              'Load, compile, initial run and warmup are worker-reported and may overlap. The journal '
              'does not isolate all startup, JIT, build or I/O costs. CPU times and peak KiB come '
              'from the process usage stamp. Peak memory need not represent the entire worker pool.', '',
              '| Group | Line | Side | Wall | Three passes | Outside | Load | Compile | Initial run | Warmup | User | System | Peak KiB |',
              '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|', *times, '',
              'Failed lines excluded from calculations — ' +
              (', '.join(map(str, report['failed_lines'])) or 'none') + '.', '']
    return '\n'.join(lines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('journal', type=Path, help='archived pairs.jsonl from wide_screen.py')
    parser.add_argument('--json', action='store_true', help='include exact measurements and receipt digests')
    args = parser.parse_args()
    report = analyze(args.journal)
    print(json.dumps(report, indent=2, allow_nan=False) if args.json else render(report))
