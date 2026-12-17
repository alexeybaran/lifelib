"""Read-only qualification gap audit for the published PoC 7 development build."""
import argparse
from collections import Counter, defaultdict
from itertools import permutations
import json
import math
from pathlib import Path
import random
import re
from statistics import median

import independent_audit as audit
from independent_audit import (CASES, LARGE, MODES, NEGATIVE, TIMING, digest, index,
                               inventory, parse, product, require, table, workload)

FIELDS = 'route case mode workers'.split()
PRODUCTS = ('ulsg', 'myga', 'va')
GRID = {(r, c, m, w): workload(r, c, m, w) for r in 'PCJ' for c in TIMING
        for m in MODES for w in (1, 4, 8) if w != 8 or c in LARGE}


def rows(path):
    return [parse(line) for line in path.read_bytes().splitlines()]


def safety(directory, records):
    expected = {(r, m) for r in 'PCJ' for m in MODES}
    adjacent = index(rows(directory/'adjacent.jsonl'), 'route mode')
    sessions = index(rows(directory/'safety7.jsonl'), 'route mode')
    inventory(adjacent, expected, 'adjacent IDs')
    inventory(sessions, expected, 'session guards')
    changed = set()
    for r, m in expected:
        a, s = adjacent[r, m], sessions[r, m]
        require(a['first_ids'] == [2**53, 2**53+1] and a['report']['status'] == 'pass'
                and re.fullmatch('[a-f0-9]{64}', a['artifact']), ('adjacent IDs', r, m))
        original = records[r, 'ulsg-base', m]
        alternate = records[r, 'S-alt', m]
        file = {'P': 'pilot' if m == 'cpu' else 'effective.json', 'C': 'Policy.dll',
                'J': 'artifact.sha256'}[r]
        report = a['report']
        changed.add((report['input'], report['hashes']['ids']))
        require(a['artifact'] == original['artifacts'][file] and report['input'] != alternate['input']
                and report['hashes']['ids'] != alternate['hashes']['ids'] and
                all(report[k] == alternate[k] for k in ('ids', 'values', 'flags', 'discrete'))
                and all(report['hashes'][k] == alternate['hashes'][k] for k in ('values', 'flags', 'discrete')),
                ('changed book or stale artifact', r, m))
        require(s['original'] != s['edited'] and s['duplicate'] == 'blocked' and
                all(s[k] is True for k in ('cancelled', 'concurrent', 'restored')), ('session', r, m))
        files = {'refs.json', 'results.json', 'data.json',
                 *('report/'+f+'.bin' for f in ('ids', 'values', 'discrete', 'flags')),
                 'artifacts/'+audit.ORIGIN[r][0]}
        if r != 'P' or m != 'recursive':
            files.add('artifacts/'+audit.ORIGIN[r][1])
        require(files <= set(s['stale_blocked']), ('stale guard', r, m))
    require(len(changed) == 1, 'inconsistent changed books')
    boundary = index(rows(directory/'boundary7.jsonl'), 'route case')
    passes = {('C', 'keys'), ('J', 'keys'), ('J', 'wide')}
    refusals = {(r, 'width10') for r in 'PCJ'} | {('P', 'typed_narrow'), ('P', 'typed_return'),
                                                  ('C', 'narrow'), ('J', 'narrow')}
    inventory(boundary, passes | refusals, 'typed boundaries')
    reasons = {('P', 'width10'): 'position domain', ('P', 'typed_narrow'): 'expected int',
               ('P', 'typed_return'): 'expected bool', ('C', 'width10'): 'fund_sub_count 10',
               ('C', 'narrow'): 'CS1503', ('J', 'width10'): 'unsupported subaccount width',
               ('J', 'narrow'): 'no method matching fee_by_amount'}
    for key, row in boundary.items():
        require(row['status'] == ('pass' if key in passes else 'refused')
                and (row.get('hashes') if key in passes else reasons[key] in row['diagnostic']), ('boundary', key))
    return dict(adjacent=len(adjacent), publication_guards=len(sessions), boundaries=len(boundary))


def changed_books(records):
    drift = []
    for r in 'PCJ':
        for mode in MODES:
            source, worker = audit.ORIGIN[r]
            if r == 'J':
                worker = 'artifact.sha256'
            if r == 'P' and mode == 'recursive':
                worker = source
            for case in CASES:
                if case.endswith(('-alt', '-alternate')):
                    base = 'ulsg-base' if case == 'S-alt' else case.rsplit('-', 1)[0]
                elif case == 'S-restore':
                    base = 'ulsg-base'
                else:
                    continue
                x, y = records[r, base, mode], records[r, case, mode]
                require(x['artifacts'][source] == y['artifacts'][source], ('source drift', r, mode, case))
                if case == 'S-restore':
                    require(x['input'] == y['input'] and x['hashes'] == y['hashes'], ('restore', r, mode))
                else:
                    require(x['input'] != y['input'] and x['hashes']['values'] != y['hashes']['values'],
                            ('inactive second book', r, mode, case))
                if x['artifacts'][worker] != y['artifacts'][worker]:
                    drift.append(dict(route=r, mode=mode, base=base, case=case, file=worker))
    return drift


def provenance(base, records):
    origins = defaultdict(set)
    for entry in rows(base/'evidence/attempts.jsonl'):
        row, identity = entry['row'], entry['identity']
        key = tuple(row[k] for k in FIELDS[:3])
        if row == records.get(key):
            require(re.fullmatch('[a-f0-9]{40}', identity['commit']), ('invalid commit', key))
            origins[key].add(identity['commit'])
    trials = table(base, 'cost_reductions', 'route')
    inventory(trials, {(r,) for r in 'PCJ'}, 'simplification trials')
    for (r,), trial in trials.items():
        prefix = base/'evidence'/('simplify-'+r)
        evidence = parse(prefix.with_suffix('.json').read_bytes())
        require(trial['patch_sha256'] == digest(prefix.with_suffix('.patch'))
                and trial['file'] == evidence['file'] and int(trial['credited']) == 0
                and len(evidence['results']) == int(trial['checked_reports']) > 0, ('trial', r))
        for case, hashes in evidence['results'].items():
            require(any(records[r, case, m]['hashes'] == hashes for m in MODES), ('trial report', r, case))
    return origins


def schedule(scope):
    rng = random.Random(7042)
    routes = list(permutations('PCJ'))
    rng.shuffle(routes)
    orders = {r: ['HF', 'FH']*10 for r in 'PCJ'}
    for order in orders.values():
        rng.shuffle(order)
    for block in range(20):
        workers = [4, 1] if block % 2 else [1, 4]
        if scope == 'full':
            workers.append(8)
        for w in workers:
            for c in CASES:
                for m in MODES:
                    for r in routes[block % 6]:
                        if (r, c, m, w) in GRID:
                            yield dict(GRID[r, c, m, w], phase='confirm', block=block, order=orders[r][block])


def check_freeze(freeze, screen, validated):
    require(freeze['commit'] == screen['commit'] and freeze['screen'] == screen['pairs_sha256'],
            'stale shortlist')
    for (r, c, m, s), report in validated.items():
        require(freeze['artifacts']['/'.join((r, c, m))][s] == report['artifact'],
                ('shortlist image differs from checked report', r, c, m, s))


def interval(points):
    require(len(points) == 20 and sorted(p['order'] for p in points) == ['FH']*10 + ['HF']*10,
            'incomplete order balance')
    import numpy as np
    ratios = [p['best'] for p in points]
    require(all(math.isfinite(x) and x > 0 for x in ratios), 'invalid ratio')
    samples = np.random.default_rng(7041).choice(ratios, size=(10000, 20))
    lo, hi = np.percentile(np.median(samples, axis=1), [2.5, 97.5]).tolist()
    status = 'unresolved'
    if all(p['clear'] for p in points):
        status = 'confirmed' if lo >= 1 else 'below' if hi < 1 else 'unresolved'
    return dict(median=median(ratios), lower=lo, upper=hi, status=status)


def confirmation(directory, screen, validated):
    log = rows(directory/'timing-attempts.jsonl')
    require(all(a['phase'] in ('screen', 'confirm') for a in log), 'unknown timing phase')
    attempts = [a for a in log if a['phase'] == 'confirm']
    path = directory/'confirmation.jsonl'
    pairs = rows(path) if path.exists() else []
    if not attempts and not pairs:
        return {}, []
    require(screen['pairs'] == screen['required'], 'confirmation before complete screen')
    check_freeze(parse((directory/'finalists.json').read_bytes()), screen, validated)
    require(log[-len(attempts):] == attempts and len(log) > len(attempts), 'mixed campaigns')
    previous = log[len(log)-len(attempts)-1]['end']
    seen = {audit.output_file(directory, a, a['side'], a['result'])
            for a in log if a['phase'] == 'screen' and 'result' in a}
    cursor, failures = 0, []
    results = defaultdict(list)
    schedule_rows = list(schedule(screen['scope']))
    require(len(pairs) <= len(schedule_rows), 'extra confirmation pairs')
    for i, spec in enumerate(schedule_rows):
        if i >= len(pairs) and cursor == len(attempts):
            break
        launch = {}
        while cursor < len(attempts) and len(launch) < 2:
            a = attempts[cursor]
            cursor += 1
            side = spec['order'][len(launch)]
            require(all(a[k] == v for k, v in spec.items()) and a['side'] == side
                    and previous <= a['start'] < a['end'], ('confirmation attempt', cursor))
            previous = a['end']
            host = a['identity']
            audit.host_check(host, screen['commit'], spec['workers'])
            require(host == attempts[0]['identity'], 'host changed during confirmation')
            if 'error' in a:
                require('result' not in a, 'contradictory attempt')
                failures.append(cursor)
                launch.clear()
                continue
            result = a['result']
            stamp = result['stamp']
            require(a['start'] <= stamp['start_unix'] < a['end']
                    and stamp['affinity'] == host['affinity'], 'stale launch')
            output = audit.output_file(directory, spec, side, result)
            require(output not in seen, 'reused timing receipt')
            seen.add(output)
            audit.elapsed(spec, side, result, validated)
            launch[side] = result
        if i >= len(pairs):
            require(len(launch) < 2, 'missing pair')
            break
        pair = pairs[i]
        require(all(pair[k] == v for k, v in spec.items()) and len(launch) == 2 and
                pair['identity'] == host and all(pair[s] == launch[s] for s in 'HF'),
                ('confirmation pair', i))
        key = tuple(spec[k] for k in FIELDS)
        results[key].append(dict(order=spec['order'], clear=pair.get('bias_review') == 'clear',
                                 best=min(pair['H']['runs_s']) / min(pair['F']['runs_s'])))
    require(cursor == len(attempts), 'unmatched trailing attempts')
    return results, failures


def matrix(screen, confirmed):
    result = {}
    for key, spec in GRID.items():
        name = '/'.join(map(str, key))
        observations = confirmed.get(key, [])
        row = dict(product=spec['product'], screen=len(screen['ratios'].get(name, [])),
                   pairs=len(observations), status='unresolved')
        if len(observations) == 20:
            row.update(interval(observations))
        result[name] = row
    return result


def audit_gates(base, directory=None, scope='core'):
    records, refs = audit.primary(base)
    validated = audit.development_tables(base, records)
    evidence = base/'evidence'
    origins = provenance(base, records)
    initial = index(rows(evidence/'initial.jsonl'), 'route case mode')
    inventory(initial, set(records), 'initial snapshot')
    saved = parse((base/'independent.json').read_bytes())['development']
    if directory is None:
        directory = evidence/'screen'
        screen = audit.campaign(directory, saved['commit'], saved['scope'], validated, refs)
        require(saved == screen, 'development digest or observation drift')
    else:
        first = rows(directory/'timing-attempts.jsonl')[0]
        screen = audit.campaign(directory, first['identity']['commit'], scope, validated, refs)
    confirmed, failures = confirmation(directory, screen, validated)
    grid = matrix(screen, confirmed)
    transfers = table(base, 'optimization', 'technique route')
    inventory(transfers, {(t, r) for t, _ in transfers for r in 'PCJ'}, 'transfer inventory')
    require(len(transfers) >= 30, 'missing transfer class')
    builds = table(base, 'builds', 'route case mode')
    require(all(row['qualified'] == 'False' for row in builds.values()), 'qualified development build')
    routes = {}
    for r in 'PCJ':
        cells = {}
        for p in PRODUCTS:
            for m in MODES:
                keys = [(r, c, m) for c in CASES if product(c) == p]
                cells[p+'/'+m] = dict(positive=sum(k[1] not in NEGATIVE for k in keys),
                                      refused=sum(k[1] in NEGATIVE for k in keys),
                                      exact_attempts=sum(bool(origins.get(k)) for k in keys))
        timing = {}
        for label, wide in [('core', False), ('W8', True)]:
            group = {k: v for k, v in grid.items() if k.startswith(r+'/') and k.endswith('/8') == wide}
            measured = [k for k in group if 'lower' in group[k]]
            timing[label] = dict(rows=len(group), screen_pairs=sum(v['screen'] for v in group.values()),
                                 pairs_missing=sum(20-v['pairs'] for v in group.values()),
                                 status=Counter(v['status'] for v in group.values()),
                                 weakest=min(measured, key=lambda k: group[k]['lower'], default=None))
        routes[r] = dict(coverage=cells, performance=timing,
                         unknown_engine=sum(k[0] == r and v['engine'] == 'unknown' for k,v in builds.items()),
                         transfers=Counter(row['status'] for (_, route), row in transfers.items() if route == r))
    packets = {}
    if (directory/'qualification.json').is_file():
        from selection import reviewed_packets
        require(digest(directory/'runs.jsonl') == digest(evidence/'runs.jsonl'), 'different coverage build')
        packets = reviewed_packets(directory)
        for route, packet in packets.items():
            for case in TIMING:
                for mode in MODES:
                    require(packet['images'][case+'/'+mode] == validated[route, case, mode, 'F']['artifact'],
                            ('reviewed image differs', route, case, mode))
            if packet['gates'].get('G3') is True:
                require(all(v['status'] == 'confirmed' for k,v in grid.items() if k.startswith(route+'/')),
                        ('performance claim through open gate', route))
    return dict(status='development', routes=routes, safety=safety(evidence, records), campaign=screen['commit'],
                screen_failures=screen['failures_awaiting_review'], confirmation_failures=failures,
                changed_book_artifact_differences=changed_books(records),
                unmatched_attempts=['/'.join(k) for k in sorted(records.keys()-origins.keys())],
                unmatched_in_initial=sum(initial[k] == records[k] for k in records.keys()-origins.keys()),
                attempt_revisions=sorted(set().union(*origins.values())),
                ledger_qualified=parse((base/'cost_totals.json').read_bytes())['qualified'],
                missing_review_packets=sorted(set('PCJ') - packets.keys()), comparisons=grid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', type=Path, help='separate timing directory for the same checked images')
    parser.add_argument('--scope', choices=['core', 'full'], default='core')
    parser.add_argument('--summary', action='store_true')
    args = parser.parse_args()
    try:
        report = audit_gates(audit.HERE, args.campaign, args.scope)
    except (ValueError, KeyError, TypeError, IndexError, OSError, ArithmeticError) as exc:
        print(json.dumps(dict(status='invalid', reason=str(exc))))
        return 1
    if args.summary:
        report.pop('comparisons')
        report['unmatched_attempts'] = len(report['unmatched_attempts'])
    print(json.dumps(report, indent=2, sort_keys=True))
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
