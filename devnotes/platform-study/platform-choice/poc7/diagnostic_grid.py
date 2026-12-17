"""Reconcile the archived cross-variant journals with the frozen 90 comparison slots."""
import argparse
import csv
import json
from pathlib import Path
import sys

import manifest
from independent_audit import index, parse, require
from sensitivity import rates

HERE = Path(__file__).resolve().parent
FIELDS = 'route case mode workers'
# TURBO.md describes failures *after* the pair was journaled. Bind by launch,
# not block number. The independent fast rerun has the same block and order.
LAUNCHERS = {
    ('reuse', 'J', 'base-2', 'cpu', 1, 1797509627.3612933): 'Outer shell failed, cause unknown',
    ('fast', 'J', 'base-2', 'cpu', 4, 1797510873.7314997): 'Wrapper parse failure after a live edit',
}


def collect(base=HERE):
    grid = index(manifest.timing, FIELDS)
    require(len(grid) == 90, 'incomplete timing grid')
    slots = {key: dict(spec, attempts=[], confirmed=False) for key,spec in grid.items()}
    launches, warnings = set(), set()
    paths = sorted((base/'evidence').glob('cross-*/pairs.jsonl'))
    require(paths, 'missing diagnostic journals')
    for path in paths:
        variant = path.parent.name.removeprefix('cross-')
        for line, raw in enumerate(path.read_bytes().splitlines(), 1):
            row = parse(raw)
            key = tuple(row[k] for k in FIELDS.split())
            require(key in grid and all(row[k] == v for k,v in grid[key].items())
                    and row['variant'] == variant+'-handover' and row['phase'] == 'diagnostic'
                    and row['qualified'] is False, ('misfiled diagnostic', variant, line))
            entry = dict(variant=variant, line=line, order=row['order'], block=row['block'])
            slots[key]['attempts'].append(entry)
            if 'error' in row:
                require(row['error'], 'missing failure reason')
                entry['error'] = row['error']
                continue
            pair = rates(row)  # Includes wide_screen.verify for both workers and the source.
            for side in 'HF':
                launch = (row[side]['stamp']['start_unix'], tuple(row[side]['stamp']['command']))
                require(launch not in launches, ('duplicate process receipt', variant, line))
                launches.add(launch)
            warning_key = (variant, *key, pair['F']['start'])
            if warning_key in LAUNCHERS:
                entry['launcher'] = LAUNCHERS[warning_key]
                warnings.add(warning_key)
            release = row['F']['stamp']['settings'].get('DOTNET_TC_QuickJitForLoops') == '0'
            entry.update(jit='release' if release else 'default', best=pair['best'],
                         first=pair['first'], middle=pair['middle'], recoveries=pair['recoveries'],
                         H=pair['H']['artifact'], F=pair['F']['artifact'])
    require(warnings == set(LAUNCHERS), 'missing original launcher failure receipt')
    return list(slots.values())


def counts(rows, variant=None):
    observed = missing = flagged = failed = pairs = 0
    for row in rows:
        attempts = [a for a in row['attempts'] if variant is None or a['variant'] == variant]
        valid = [a for a in attempts if 'best' in a]
        flagged += sum('launcher' in a for a in valid)
        pairs += len(valid)
        failed += len(attempts)-len(valid)
        if any('launcher' not in a for a in valid):
            observed += 1
        if not valid:
            missing += 1
    return (len(rows), pairs, failed, flagged, len(rows)-missing, observed, missing)


def markdown(rows):
    variants = sorted({a['variant'] for r in rows for a in r['attempts']})
    lines = ['# Diagnostic coverage across builds', '',
             'Each reported ratio uses H minimum warm seconds divided by F minimum warm seconds '
             'within the same invocation pair. Each entry links to its raw journal line. '
             'No pair is selected as representative. No diagnostic counts toward confirmation. '
             '**All 90 confirmations remain open.**', '',
             'Observed slots have at least one complete checked pair. Clean slots have at least one '
             'such pair without a known launcher failure. Missing slots have no complete checked pair. '
             'The same slot can appear in several builds. The union counts it once.', '',
             '| Scope | Required | Pairs | Failed pairs | Launcher flags | Observed slots | Clean slots | Missing slots |',
             '|---|---:|---:|---:|---:|---:|---:|---:|']
    def add(name, subset, variant=None):
        lines.append('| '+name+' | '+' | '.join(map(str,counts(subset,variant)))+' |')
    add('Union',rows)
    for route in manifest.routes:
        add('Route '+route,[r for r in rows if r['route']==route])
    for n in (1,4,8):
        add('W'+str(n),[r for r in rows if r['workers']==n])
    for variant in variants:
        add(variant,rows,variant)
    lines += ['', '## Launcher failures', '',
              'See [TURBO.md](TURBO.md). The journal retains the completed worker results. '
              'A subsequent attempt never cancels a flag on the original pair.', '']
    for row in rows:
        for a in row['attempts']:
            if 'launcher' in a:
                lines.append(f"- {link(a)} — {a['launcher']}.")
    lines += ['', '## All required slots', '',
              'HF means control first. FH means candidate first. The default JIT is implicit. '
              'Nonzero Julia recovery counts are shown. Each slot is a workload, independent '
              'of how many variants have been tried.', '',
              '| Route | Product | Revision | Mode | W | Policies | Fields | Diagnostic pairs |',
              '|---|---|---|---|---:|---:|---:|---|']
    for row in rows:
        results = '<br>'.join(map(link,row['attempts'])) or 'Missing'
        lines.append(f"| {row['route']} | {row['product']} | {row['case']} | {row['mode']} | "
                     f"{row['workers']} | {row['policies']} | {row['fields']} | {results} |")
    return '\n'.join(lines)


def link(a):
    label = f"{a['variant']} L{a['line']} {a['order']}"
    if 'error' in a:
        label += ' failed'
    else:
        if a['jit'] != 'default':
            label += ' '+a['jit']
        label += f" {a['best']:.1%}"
        if a['recoveries']:
            label += f" ({a['recoveries']} recoveries)"
        if 'launcher' in a:
            label += ' ⚠ launcher'
    return f"[{label}](evidence/cross-{a['variant']}/pairs.jsonl#L{a['line']})"


def write_csv(rows, stream):
    writer = csv.DictWriter(stream, fieldnames=[*rows[0], 'observed','clean'],lineterminator='\n')
    writer.writeheader()
    for row in rows:
        _,_,_,_,observed,clean,_ = counts([row])
        writer.writerow(dict(row,observed=bool(observed),clean=bool(clean),
                             attempts=json.dumps(row['attempts'], separators=(',',':'), allow_nan=False)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv', action='store_true', help='one row per slot with all raw ratios and worker hashes')
    args = parser.parse_args()
    slots = collect()
    if args.csv:
        write_csv(slots,sys.stdout)
    else:
        print(markdown(slots))
