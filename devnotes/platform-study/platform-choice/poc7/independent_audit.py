"""Audit PoC 7 development receipts without importing the trial, worker or scoring code.

Checks the saved development snapshot by default. Optional scratch verification
reads original binary reports. Timing replay also requires the append-only side
ledger, the frozen timing commit and the matching shipped validation receipts.
"""
import argparse
import csv
import hashlib
from itertools import permutations
import json
import math
from pathlib import Path
import random
import re
from statistics import median
import sys


HERE = Path(__file__).resolve().parent
MODES = ('recursive', 'cpu')
CASES = """
ulsg-base myga-base myga-transfer base-2 amount2-2 annual-2 annual-3 lag1-2 lag2-2
month1-2 month2-2 amount1-2 quarter-2 quarter-3 quarterdoc-2 quarterdoc-3 credit-2
credit-3 credit-4 withdrawal-2 current-2 guard-2 preissue-2 override-2 restore-2 fee-2
h1-2 h2-2 h2-3 new1-2 new2-2 regression-guard-2 regression-threshold-2
regression-threshold-2-alternate regression-annual-2 regression-annual-2-alternate
distinct-new1-3 new3-2 new4-2 new4-3 M-forward M-reverse M-cycle V-upstream V-start
V-invalid U1 U2 V-elif V-elif-threshold V-elif-threshold-alt V-guard-year
V-guard-year-alt V-current-fee V-current-fee-alt S-alt S-fee S-fee-alt S-grace
S-restore S-tax
""".split()
NEGATIVE = {'V-invalid', 'M-cycle'}
# Storage order is policy, field, month. Column labels are part of the schema.
SHAPES = {'ulsg': (9, 757), 'myga': (14, 495), 'va': (23, 735)}
SCHEMA = {
    'ulsg': (
        'pols_if premiums claims_death claims_lapse claims_refund withdrawals expenses premium_taxes '
        'net_cf av_pp sg_pp mth_deduction_forgone_pp status grace_mth is_guar_active',
        'duration_mth duration policy_year age is_active is_premium_mth is_lapsed is_guar_active '
        'is_guar_supported is_shortfall grace_mth status rop_anniversary grace_expired'),
    'myga': (
        'pols_if premiums withdrawals claims_death claims_lapse claims_annuitization claims_maturity '
        'commissions expenses premium_taxes net_cf av_pp mgsv_pp mva_pp surr_value_pp pols_lapse',
        'duration_mth is_active duration policy_year age gp_index in_gp_window surr_charge_id '
        'surr_charge_year mva_term_years mva_in_force'),
    'va': (
        'pols_if pols_lapse premiums asset_charges fees_glwb fees_gmdb maint_fees withdrawals glwb_payments '
        'claims_death claims_lapse surr_benefit_pp expenses net_cf av_pp sa_pp_1 fund_expense_pp gwb_pp gawa_pp db_pp '
        'lapse_wd_factor bonus_pp',
        'duration_mth is_active policy_year duration age age_at_anniv contract_quarter is_anniv '
        'is_quarterly_anniv is_year_start anniv_mth year_open_mth depleted_open is_wd_month is_wd_taken '
        'is_first_wd has_wd_by wd_in_year is_stepup is_gwb_adj_date bonus_end depleted_flag')
}
TIMING = {'myga-base': (16, 11200), 'myga-transfer': (16, 11200),
          'base-2': (20, 6647), 'amount2-2': (22, 6647),
          'ulsg-base': (15, 9000), 'S-fee': (15, 9000)}
LARGE = {'ulsg-base', 'myga-base', 'base-2'}
ORIGIN = {'P': ('effective.json', 'pilot'), 'C': ('Source.cs', 'Policy.dll'),
          'J': ('revision.jl', 'report.jl')}
SPOT = LARGE | {'V-guard-year', 'V-guard-year-alt', 'V-current-fee', 'V-current-fee-alt',
                'S-alt', 'S-fee-alt', 'myga-transfer', 'amount2-2'} | NEGATIVE


def require(ok, detail):
    if not ok:
        raise ValueError(str(detail))


def parse(text):
    def unique(items):
        data = dict(items)
        require(len(data) == len(items), 'duplicate JSON key')
        return data

    def invalid(value):
        raise ValueError('nonfinite JSON value ' + value)

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def product(case):
    if case in {'myga-transfer', 'myga-base', 'M-forward', 'M-reverse', 'M-cycle', 'U1'}:
        return 'myga'
    if case == 'ulsg-base' or case.startswith('S-'):
        return 'ulsg'
    return 'va'


def index(rows, fields):
    result = {}
    for row in rows:
        key = tuple(row[name] for name in fields.split())
        require(key not in result, ('duplicate', key))
        result[key] = row
    return result


def table(base, name, fields):
    with (base / (name + '.csv')).open(newline='') as stream:
        reader = csv.DictReader(stream)
        require(len(set(reader.fieldnames)) == len(reader.fieldnames), name)
        return index(reader, fields)


def inventory(items, keys, label):
    missing = keys - items.keys()
    extra = items.keys() - keys
    require(not missing and not extra, (label, 'missing', sorted(missing), 'extra', sorted(extra)))


def refusal(row):
    reason = row['reason'].splitlines()[0].lower()
    require(row['exit'] != 0 and not row.get('hashes'), 'published negative or zero exit')
    if row['case'] == 'M-cycle':
        require('cycle' in reason and 'commissions' in reason, 'wrong cycle')
    else:
        require('negative history' in reason and 'premiums' in reason, 'wrong invalid read')
        if row['route'] != 'P':
            marker = {('J', 'recursive'): 'inv_return_mth', ('J', 'cpu'): 'month -1 in premiums',
                      ('C', 'recursive'): 'Projection.ComputePremiums(', ('C', 'cpu'): "Parameter 'month'"}
            require(marker[row['route'], row['mode']] in row['failure'], 'invalid failure trace')


def primary(base):
    frozen = parse((base / 'freeze.json').read_text())
    require(frozen['cases'] == CASES and len(set(CASES)) == 61, 'case drift')
    require([frozen[k] for k in ('floor', 'seed', 'screen', 'pairs', 'bootstrap')] ==
            [1, 7041, 6, 20, 10000], 'protocol drift')
    raw = base / 'evidence'
    refs = index(map(parse, (raw / 'references.jsonl').read_text().splitlines()), 'case')
    inventory(refs, {(c,) for c in CASES if c not in NEGATIVE}, 'oracle inventory')
    fields = 'route case mode'
    coverage = table(base, 'coverage', fields)
    builds = table(base, 'builds', fields)
    records = index(map(parse, (raw / 'runs.jsonl').read_text().splitlines()), fields)
    keys = {(r, c, m) for r in 'PCJ' for c in CASES for m in MODES}
    for rows, label in ((records, 'primary'), (builds, 'builds'), (coverage, 'coverage')):
        inventory(rows, keys, label)
    for key, row in records.items():
        route, case, mode = key
        p = product(case)
        summary, build = coverage[key], builds[key]
        negative = case in NEGATIVE
        status = 'refused' if negative else 'pass'
        require(summary['product'] == p and summary['expected'] == ('reject' if negative else 'pass'), key)
        require(summary['status'] == build['status'] == row['status'] == status, key)
        require(summary['reason'] == row.get('reason', '').partition('\n')[0], key)
        source, image = ORIGIN[route]
        artifacts = row['artifacts']
        require(build['source_sha256'] == artifacts.get(source, '') and
                build['worker_sha256'] == artifacts.get(image, ''), ('unbound build', key))
        if negative:
            refusal(row)
            if case == 'V-invalid' and route != 'P':
                require(row['control'] == records[route, 'amount2-2', mode]['artifacts'][source], key)
            continue
        require(artifacts[source] == records[route, case, 'recursive']['artifacts'][source],
                ('mode source drift', key))
        if route != 'P' or mode == 'cpu':
            require(re.fullmatch('[a-f0-9]{64}', artifacts[image]), key)
        ref = refs[case,]
        cols, labels = (s.split() for s in SCHEMA[p])
        require((ref['columns'], ref['labels']) == (cols, labels), ('schema', case))
        n, t = SHAPES[p]
        require(row['exit'] == 0 and row['input'] == ref['inputs'] and row['oracle'] == ref['oracle'], key)
        require(row['ids'] == row['flags'] == n and row['values'] == n*t*len(cols) and
                row['discrete'] == n*t*len(labels) and math.isfinite(row['max_abs']), ('dimensions', key))
        require(set(row['hashes']) == {'ids', 'flags', 'discrete', 'values'}, key)
        for field in ('ids', 'flags', 'discrete'):
            require(row['hashes'][field] == ref['digests'][field], (field, key))
        require(ref['digests']['flags'] == sha(bytes(n*8)), ('nonzero status', case))
        if p == 'va':
            require(row['consumers'] == n*t*2 and row['consumer_errors'] == 0, ('consumers', key))
        if mode == 'cpu' and route in 'CJ':
            audit = row['audit']
            require(audit['scheduled_instances'] > 0, key)
            if route == 'J':
                require(audit['demand_cell_methods'] == 0 and audit['cells_audited'] > 0 and
                        sha((audit['artifact_sha256'] + '\n').encode()) == artifacts['artifact.sha256'], key)
            else:
                require(audit['poisoned_methods'] > 0 and
                        audit['generated'].lower() == artifacts['Generated.cs'] and
                        audit['formulas'].lower() == artifacts['Formulas.cs'], key)
    return records, refs


def workload(route, case, mode, workers):
    width, size = TIMING[case]
    control = {'J': 'julia', 'C': 'dotnet', 'P': 'cpp' if mode == 'cpu' else 'incumbent'}
    require(workers in (1, 4) or (workers == 8 and case in LARGE), 'invalid worker count')
    return dict(route=route, case=case, mode=mode, product=product(case), workers=workers, fields=width,
                policies=100000 if workers == 8 and mode == 'cpu' else size,
                control=control[route], floor=1.0)


def development_tables(base, records):
    grid = table(base, 'bench', 'route case mode workers')
    portfolio = table(base, 'portfolio', 'route case mode side')
    triples = {(r, c, m) for r in 'PCJ' for c in TIMING for m in MODES}
    inventory(grid, {(*k, w) for k in triples for w in ('1', '4', '8')
                     if w != '8' or k[1] in LARGE}, 'bench')
    inventory(portfolio, {(*k, s) for k in triples for s in 'HF'}, 'portfolio')
    for key, row in grid.items():
        spec = workload(*key[:3], int(key[3]))
        require(all(row[k] == str(v) for k, v in spec.items()), key)
        require(row['status'] == 'unresolved' and row['pairs'] == '0' and
                not any(row[v] for v in ('median', 'lower', 'upper')), 'development cannot confirm parity')
    raw = {}
    for line in (base / 'evidence/portfolio.jsonl').read_bytes().splitlines():
        require(sha(line) not in raw, 'duplicate portfolio receipt')
        raw[sha(line)] = parse(line)
    validated = {}
    for key, row in portfolio.items():
        route, case, mode, side = key
        receipt = raw.pop(row['receipt'])
        require(tuple(receipt[k] for k in ('route', 'case', 'mode', 'side')) == key, key)
        proof = receipt['report']
        require(proof['case'] == case and proof.get('side', side) == side and proof.get('mode', mode) == mode, key)
        n, t = SHAPES[product(case)]
        width = TIMING[case][0]
        checked = proof['checked']
        require(row['status'] == 'pass' and row['artifact'] == proof['artifact'] and
                re.fullmatch('[a-f0-9]{64}', proof['artifact']), key)
        require(int(row['fields']) == width and checked['values'] == int(row['values']) == n*t*width and
                checked['strict_errors'] == 0 and checked['max_abs_error'] == float(row['max_abs_error']), key)
        if route == 'C' and side == 'F':
            require(proof['source'] == records[route, case, mode]['artifacts']['Source.cs'], key)
        validated[key] = proof
    require(not raw, 'unmatched validation receipts')
    for name, fields in (('score', 'route'), ('sensitivity', 'scenario route')):
        rows = table(base, name, fields)
        scenarios = ('Default', 'Frequent', 'Batch', 'Service', 'Engine')
        inventory(rows, {(r,) for r in 'PCJ'} if name == 'score' else
                  {(s, r) for s in scenarios for r in 'PCJ'}, name)
        require(all(not r['score'] for r in rows.values()), 'score through incomplete gate')
    return validated


def arrays(root, case, ref):
    import numpy as np
    folder = root / 'gold'
    metadata = folder / (case + '.json')
    require(digest(metadata) == ref['oracle'], ('stale oracle', case))
    meta = parse(metadata.read_text())
    require(meta['key'] == case and all(meta[k] == ref[k] for k in ('columns', 'labels', 'digests', 'inputs')),
            ('oracle mismatch', case))
    n, t = SHAPES[product(case)]
    with np.load(folder / (case + '.npz'), allow_pickle=False) as data:
        reference = {field: data[field] for field in ('ids', 'flags', 'discrete', 'values')}
    for name, a in reference.items():
        shape = (n,) if name in ('ids', 'flags') else (n, len(ref['columns' if name == 'values' else 'labels']), t)
        require(a.shape == shape and a.dtype == ('<f8' if name == 'values' else '<i8') and
                np.isfinite(a).all() and sha(a.tobytes()) == ref['digests'][name], (case, name))
    require(len(set(meta['ids'])) == n and meta['ids'] == reference['ids'].tolist(), ('policy labels', case))
    return reference


def raw_reports(root, records, refs, cases):
    import numpy as np
    checked = 0
    for case in sorted(cases):
        expected = None if case in NEGATIVE else arrays(root, case, refs[case,])
        for route in 'PCJ':
            for mode in MODES:
                key = route, case, mode
                row = records[key]
                work = root / 'screen' / route / case / mode
                require(int((work / 'status').read_text()) == row['exit'], ('stale status', key))
                logs = ''.join((work / name).read_text(errors='replace') for name in ('stderr.log', 'stdout.log'))
                require(sha(logs.encode()) == row['log_sha256'], ('stale logs', key))
                artifacts = work / 'artifacts'
                if route == 'C' and case == 'V-invalid':
                    artifacts = work / 'out/artifacts' / mode / 'amount2'
                for name, fingerprint in row['artifacts'].items():
                    require(Path(name).name == name and digest(artifacts / name) == fingerprint,
                            ('stale artifact', key, name))
                report = work / 'report'
                if expected is None:
                    require(not report.exists() or not any(report.iterdir()), ('published failure', key))
                else:
                    require(sorted(p.name for p in report.iterdir()) == sorted(k + '.bin' for k in expected), key)
                    for name, a in expected.items():
                        path = report / (name + '.bin')
                        require(path.stat().st_size == a.nbytes and digest(path) == row['hashes'][name], (key, name))
                        if name != 'values':
                            continue  # Integral digests were also checked against the oracle.
                        actual = np.fromfile(path, '<f8').reshape(a.shape)
                        delta = np.abs(actual - a)
                        valid = np.isfinite(actual) & (delta <= 1e-6 + 1e-10 * np.abs(a)) & ((a != 0) | (actual == 0))
                        if not valid.all():
                            i = tuple(np.argwhere(~valid)[0])
                            raise ValueError((key, i, actual[i], a[i]))
                        require(float(delta.max()) == row['max_abs'], ('wrong maximum deviation', key))
                        if product(case) == 'ulsg':
                            for label in ('status', 'grace_mth', 'is_guar_active'):
                                j = refs[case,]['columns'].index(label)
                                require(np.array_equal(a[:, j], actual[:, j]), (key, label))
                checked += 1
    return checked


def schedule(scope):
    # Reconstruct the frozen order from the protocol without reading blocks.json.
    orders = list(permutations('PCJ'))
    random.Random(7041).shuffle(orders)
    for block, routes in enumerate(orders):
        workers = [4, 1] if block % 2 else [1, 4]
        if scope == 'full':
            workers.append(8)
        for w in workers:
            for case in CASES:
                if case not in TIMING or w == 8 and case not in LARGE:
                    continue
                for mode in MODES:
                    for route in routes:
                        yield dict(workload(route, case, mode, w), block=block,
                                   order='FH' if block % 2 else 'HF', phase='screen')


def host_check(identity, commit, w):
    require(identity['commit'] == commit and re.fullmatch('[a-f0-9]{40}', commit), 'timing revision')
    capacity = len(set(identity['affinity']))
    if identity['quota'] != 'max':
        capacity = min(capacity, int(identity['quota']) // int(identity['period']))
    require(identity['available'] == capacity and w <= capacity, 'insufficient worker quota')


def elapsed(spec, side, result, validated):
    route, mode, case = spec['route'], spec['mode'], spec['case']
    w, n, width = spec['workers'], spec['policies'], spec['fields']
    key = route, case, mode, side
    times = result['runs_s']
    require(len(times) == 3 and all(type(x) in (float, int) and math.isfinite(x) and x > 0 for x in times), key)
    require(result['case'] == case and result.get('mode', mode) == mode and result.get('side', side) == side, key)
    require(result['artifact'] == result['verified_artifact'] == validated[key]['artifact'], ('stale image', key))
    checked = result['checked']
    count = width * SHAPES[product(case)][1]
    require(checked['values'] == count and 0 <= checked['strict_errors'] <= count and
            math.isfinite(checked['max_abs_error']) and checked['max_abs_error'] >= 0, ('aggregate', key))
    output = checked['output_sha256']
    require(re.fullmatch('[a-f0-9]{64}', output) and output == result['verified_output'] and
            result['outputs'] == [output] * 3 and result['flags'] == 0, ('unverified output', key))
    stamp = result['stamp']
    require(stamp['exit'] == 0 and stamp['wall_s'] >= sum(times), ('invalid measurement interval', key))
    if route == 'P' and mode == 'recursive':
        require(result['gather'] == validated[key]['gather'] and result['workers'] == len(set(result['pids'])) == w
                and result['warmup'] == output, ('gather or pool', key))
        worker = result['timing']
    else:
        worker = result['worker']
    if mode == 'recursive' and (side == 'H' or route == 'P'):
        require(worker['n_projection_items'] == n and worker['threads'] == w and
                worker['book'] == 'timing' + str(n) and worker['platform'] == spec['control'], key)
    elif mode == 'cpu' and (side == 'H' or route == 'P'):
        require(worker['policies'] == n and worker['workers'] == w and worker['precision'] == 'f64' and
                worker['model'] == spec['product'] and worker['platform'] == spec['control'] and
                worker['ok'] and not worker['errors']['flags'] and not worker['errors']['policies'] and
                stamp['settings']['PILOT_CPU_SORT'] == '0', ('loop dimensions or errors', key))
    elif route == 'C':
        require(worker['n'] == n and worker['threads'] == w and worker['columns'] == width and
                worker['image'].lower() == result['artifact'] and worker['output'].lower() == output
                and worker['mode'] == mode and not worker['flags'], ('C# worker', key))
    else:
        require(worker['workers'] == w and worker['policies'] == n and worker['columns'] == width and
                worker['artifact_sha256'] == result['artifact'] and worker['output_sha256'] == output
                and not worker['flags'], ('Julia worker', key))
    require(worker.get('runs_s', times) == times, ('pass drift', key))
    for label in ('warm_run_s', 'best_s'):
        if label in worker:
            require(math.isclose(worker[label], min(times), rel_tol=0, abs_tol=1e-8), ('wrong pass', key))
    return times


def output_file(root, spec, side, result):
    """Derive a path relative to the replay root. Never follow commands from receipts."""
    case, route, mode = spec['case'], spec['route'], spec['mode']
    task = 'unseen' if product(case) == 'ulsg' else product(case)
    if route == 'P' and mode == 'recursive':
        prefix = Path('mx2cy') / case / side
        suffix = task + '_totals.bin'
    else:
        home = Path('portfolio') / case
        if route == 'P':
            prefix = home / 'cpp' / side
        else:
            prefix = home / (route if side == 'F' else spec['control']) / mode
        if side == 'F' and route != 'P':
            suffix = 'totals.bin'
        elif mode == 'cpu':
            suffix = 'out/totals_' + str(spec['policies']) + '.bin'
        else:
            suffix = 'out/' + task + '_totals.bin'
    token = '/' + (prefix / 'runs').as_posix() + '/'
    ids = {arg.partition(token)[2].split('/')[0] for arg in result['stamp']['command'] if token in arg}
    require(len(ids) == 1 and next(iter(ids)).isdigit(), ('missing run directory', prefix))
    path = root / prefix / 'runs' / ids.pop() / suffix
    require(path.resolve().is_relative_to(root.resolve()), 'untrusted output path')
    return path


def aggregate(root, path, spec, receipt, refs, cache):
    import numpy as np
    case, n, width = spec['case'], spec['policies'], spec['fields']
    key = case, n, width
    if key not in cache:
        shipped = arrays(root, case, refs[case,])['values'][:, :width]
        total = np.zeros_like(shipped[0])
        for i in range(n):
            total += shipped[i % len(shipped)]
        counts = n // len(shipped) + (np.arange(len(shipped)) < n % len(shipped))
        tolerance = np.sum(counts[:, None, None] * (1e-6 + 1e-10 * np.abs(shipped)), axis=0)
        cache[key] = total, tolerance, (shipped == 0).all(axis=0)
    total, tolerance, zero = cache[key]
    require(digest(path) == receipt['output_sha256'] and path.stat().st_size == total.nbytes, path)
    actual = np.fromfile(path, '<f8').reshape(total.shape)
    delta = np.abs(actual - total)
    require(np.isfinite(actual).all() and (delta <= tolerance).all() and (actual[zero] == 0).all(), path)
    strict = (delta > 1e-6 + 1e-10 * np.abs(total)) | ((total == 0) & (actual != 0))
    require(int(strict.sum()) == receipt['strict_errors'] and float(delta.max()) == receipt['max_abs_error'], path)


def ratios(h, f):
    return {'best': min(h)/min(f), 'middle': median(h)/median(f), 'first': h[0]/f[0]}


def campaign(directory, commit, scope, validated, refs, raw=None):
    """Check a full ordered history or a contiguous prefix, including any interrupted last pair."""
    expected = list(schedule(scope))
    attempt_bytes = (directory / 'timing-attempts.jsonl').read_bytes()
    pair_bytes = (directory / 'screen-pairs.jsonl').read_bytes()
    attempts = [(i, parse(line)) for i, line in enumerate(attempt_bytes.splitlines(), 1)]
    attempts = [(i, a) for i, a in attempts if a['phase'] == 'screen']
    rows = [parse(line) for line in pair_bytes.splitlines()]
    require(len(rows) <= len(expected), 'excess observations')
    cursor = 0
    last_end = 0
    campaigns = {}
    seen = set()
    strict = 0
    cache = {}
    failures = []
    host = None
    for i, spec in enumerate(expected):
        if i >= len(rows) and cursor == len(attempts):
            break
        pair = rows[i] if i < len(rows) else None
        if pair:
            require(all(pair[k] == v for k, v in spec.items()), ('out of order or dimension change', i))
        launch = {}
        # A failed attempt can only be followed by the same pair starting over.
        while cursor < len(attempts) and len(launch) < 2:
            line_number, a = attempts[cursor]
            cursor += 1
            require(all(a[k] == v for k, v in spec.items()), ('unexpected attempt', cursor))
            side = spec['order'][len(launch)]
            require(a['side'] == side and last_end <= a['start'] < a['end'], ('overlap or order', cursor))
            last_end = a['end']
            if host is None:
                host = a['identity']
            host_check(host, commit, spec['workers'])
            require(a['identity'] == host, 'host changed')
            if 'error' in a:
                require('result' not in a, 'contradictory attempt')
                signal = re.search(r'signal (\d+):', a['error'])
                failures.append(dict(spec, line=line_number, side=side,
                                     signal=int(signal[1]) if signal else None,
                                     error_sha256=sha(a['error'].encode()),
                                     elapsed_s=a['end']-a['start']))
                launch.clear()
                continue
            result = a['result']
            stamp = result['stamp']
            require(a['start'] <= stamp['start_unix'] < a['end'] and
                    stamp['affinity'] == host['affinity'], ('wrong invocation', cursor))
            output = output_file(raw or directory, spec, side, result)
            require(output not in seen, ('reused timing process receipt', output))
            seen.add(output)
            times = elapsed(spec, side, result, validated)
            if raw:
                aggregate(raw, output, spec, result['checked'], refs, cache)
            launch[side] = result, times
        if pair is None:
            require(len(launch) < 2, 'missing completed pair')
            break
        require(len(launch) == 2 and pair['identity'] == host and
                all(pair[s] == launch[s][0] for s in 'HF'), ('missing or mismatched attempt', i))
        key = '/'.join(str(spec[k]) for k in ('route', 'case', 'mode', 'workers'))
        ratios_i = ratios(launch['H'][1], launch['F'][1])
        strict += sum(pair[s]['checked']['strict_errors'] for s in 'HF')
        campaigns.setdefault(key, []).append(dict(block=spec['block'], order=spec['order'], **ratios_i))
    require(cursor == len(attempts), 'unmatched trailing attempts')
    medians = {k: median(p['best'] for p in v) for k, v in campaigns.items() if len(v) == 6}
    closest = min(medians, key=lambda k: abs(medians[k] - 1), default=None)
    return dict(scope=scope, commit=commit, pairs=len(rows), required=len(expected), attempts=cursor,
                attempts_sha256=sha(attempt_bytes), pairs_sha256=sha(pair_bytes),
                failures_awaiting_review=failures, strict_aggregate_deviations=strict,
                ratios=campaigns, six_block_medians=medians, nearest_floor=closest,
                next_pair=expected[len(rows)] if len(rows) < len(expected) else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, default=HERE)
    parser.add_argument('--raw', type=Path, help='RUN with original binary outputs and gold references')
    parser.add_argument('--all-reports', action='store_true', help='verify binaries for all 366 primary slots')
    parser.add_argument('--campaign', type=Path, help='directory containing both timing JSONL files')
    parser.add_argument('--commit', help='expected 40-digit revision of the timing campaign')
    parser.add_argument('--scope', choices=['core', 'full'], default='core')
    args = parser.parse_args()
    if args.all_reports and not args.raw:
        parser.error('--all-reports requires --raw')
    if bool(args.campaign) != bool(args.commit):
        parser.error('--campaign and --commit must be supplied together')
    records, refs = primary(args.snapshot)
    validated = development_tables(args.snapshot, records)
    report = dict(automated=True, human_review=False, qualified=False, primary=len(records),
                  positive=sum(row['status'] == 'pass' for row in records.values()),
                  portfolio=len(validated), binary_replays=0)
    if args.raw:
        cases = CASES if args.all_reports else SPOT
        report.update(binary_replays=raw_reports(args.raw, records, refs, cases), binary_cases=sorted(cases))
    status = 0
    if args.campaign:
        timing = campaign(args.campaign, args.commit, args.scope, validated, refs, args.raw)
        report.update(development=timing)
        if timing['next_pair'] or timing['failures_awaiting_review']:
            status = 2
    print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    return status


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (ValueError, KeyError, OSError, TypeError, IndexError, ArithmeticError) as error:
        sys.exit(f'Independent audit failed: {error}')
