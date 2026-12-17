"""Generate and independently check the separate PoC 7 distinct-policy diagnostic.

    python distinct7.py prepare "$RUN/distinct7"
    python distinct7.py inspect "$RUN/distinct7"
    python distinct7.py oracle "$RUN/distinct7" --compare-cyclic
    python distinct7.py verify "$RUN/distinct7" --case S-fee --report /path/to/report

Use --timing-size throughout with a separate destination for the full-sized books.
--values accepts headerless C-order FP64 reports when a control lacks IDs and flags.
Neither the oracle nor the diagnostic writes per-policy answers or runs a worker.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

import manifest
from truth import ref, STUDY

sys.path.insert(0, str(STUDY/'native-study'))
from distinct_book import make_book, inputs

CASES = {spec[1]: product for product, spec in manifest.books.items()}
SEED = 7041


def read(path):
    return json.loads(path.read_text())


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def digests(directory):
    return {str(p.relative_to(directory)): sha(p) for p in directory.rglob('*') if p.is_file()}


def array(book, name):
    metadata = read(book/'data.json')[name]
    dtype = np.dtype(metadata['dtype']).newbyteorder('<')
    return np.fromfile(book/'data'/(name+'.bin'), dtype).reshape(metadata['shape'], order='F')


def field_names(product):
    fields = read(STUDY/'gpu-pilot/backends/schedule'/(product+'.json'))['inputs']['fields']
    names = {field['name'] for field in fields if field['role'] == 'policy'}
    if product == 'va':
        names.add('sa_pp_init_array')
    return names


def generate(book, case, timing_size=False):
    """Apply one permutation to policy fields, horizons, auxiliary arrays and CSV metadata."""
    product = CASES[case]
    base = inputs(product)
    points = read(base/'results.json')['points']
    count = manifest.books[product][2] if timing_size else points
    book.mkdir(parents=True, exist_ok=False)
    make_book(product, count, book)
    order = np.random.default_rng(SEED).permutation(count)
    # Native distinct_book has an unchanged centre weight for odd counts.
    for name in sorted(field_names(product)):
        values = array(book, name)
        if name == 'policy_count' and count % 2:
            values[count//2] *= 1 + .025/(count+1)
        if product == 'ulsg' and name == 'wd_pp':
            ref.require(not values.any(), 'ULSG withdrawal fixture drift')
            values[::points] = 100.0
        values[order].ravel(order='F').tofile(book/'data'/(name+'.bin'))
    schema = read(book/'results.json')
    schema.pop('totals_shipped', None)
    schema['proj_len'] = [schema['proj_len'][i] for i in order]
    (book/'results.json').write_text(json.dumps(schema)+'\n')
    shutil.copyfile(base/'formulas.json', book/'formulas.json')
    supp = read(book/'supplement.json')
    for key, data in supp['numeric'].items():
        supp['numeric'][key] = [data[i] for i in order]
    metadata = [supp['policy_metadata'][i] for i in order]
    weights = array(book, 'policy_count')
    wd = array(book, 'wd_pp') if product == 'ulsg' else None
    for i, record in enumerate(metadata):
        record['policy_count'] = str(float(weights[i]))
        if wd is not None:
            record['wd_pp'] = str(float(wd[i]))
        if timing_size:
            record['policy_id'] += '-'+record['point_id']
    supp['policy_metadata'] = metadata
    (book/'supplement.json').write_text(json.dumps(supp)+'\n')
    with (book/'model_point_table_sec.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(metadata[0]))
        writer.writeheader()
        writer.writerows(metadata)


def imbalance(lengths):
    """Policy-month counts under contiguous equal-row partitions, before actual dispatch."""
    return {str(w): [int(chunk.sum()) for chunk in np.array_split(lengths, w)] for w in (1,4,8)}


def inspect(book, case, timing_size=False):
    product = CASES[case]
    base = inputs(product)
    schema = read(book/'results.json')
    ids, weights = (array(book, name) for name in ('point_id','policy_count'))
    n = schema['points']
    shipped = read(base/'results.json')
    rows = (ids-1) % shipped['points']
    ref.require(np.array_equal(ids, np.random.default_rng(SEED).permutation(n)+1)
                and not np.array_equal(ids, np.arange(1,n+1)), 'wrong ID order')
    ref.require(np.isfinite(weights).all() and (weights > 0).all() and
                np.all(weights != array(base,'policy_count')[rows]) and
                len(set(zip(rows, weights))) == n, 'unchanged or repeated exposure')
    lengths = np.asarray(schema['proj_len'])
    original = np.asarray(shipped['proj_len'])
    ref.require(np.array_equal(lengths, original[rows]), 'misaligned horizons')
    with tempfile.TemporaryDirectory() as tmp:
        expected = Path(tmp)/case
        generate(expected, case, timing_size)
        actual = digests(book)
        ref.require(actual == digests(expected), 'distinct input drift or unexpected files')
    return dict(case=case, product=product, seed=SEED, points=n, qualified=False,
                input=ref.fingerprint(book), files_sha256=hashlib.sha256(
                    json.dumps(actual, sort_keys=True).encode()).hexdigest(),
                horizons=len(set(lengths)), month_load=imbalance(lengths),
                cyclic_month_load=imbalance(np.resize(original, n)),
                min_exposure=float(weights.min()), max_exposure=float(weights.max()))


def layout(product, schema):
    columns = list(schema['quantities'])
    if product == 'va':
        columns += ['lapse_wd_factor','bonus_pp']
    return columns, list(ref.e.RULES['discrete'][product])


def project(model, product, schema, index, point_id):
    """One raw formula projection, with independent expense and net cash flow changes."""
    columns, labels = layout(product, schema)
    month_count = schema['proj_len'][index]
    cash = np.zeros((len(columns),schema['T']), dtype='<f8')
    decisions = np.zeros((len(labels),schema['T']), dtype='<i8')
    cells = model.policy(index)
    try:
        ref.require(cells['point_id']() == point_id and cells['proj_len']() == month_count,
                    'wrong policy or horizon', point_id)
        calls = schema.get('calls') or {}
        roots = [calls.get(k,[k]) for k in columns]
        for t in range(month_count):
            for j,(cell,*args) in enumerate(roots):
                cash[j,t] = cells[cell](t,*(model.refs.get(a,a) for a in args))
            for j,name in enumerate(labels):
                if name != 'wd_in_year':
                    decisions[j,t] = cells[name](t)
        if product == 'va':
            year, prefix = ref.oracle.ledger(cells, month_count, 'base')
            ref.require(np.array_equal(year, [cells['is_wd_year'](t) for t in range(month_count)]),
                        'contract-year withdrawal mismatch', point_id)
            decisions[labels.index('wd_in_year'),:month_count] = prefix
        active = decisions[labels.index('is_active')].astype(bool)
        if product == 'myga':
            charge = 0.1875 * cash[columns.index('pols_if')] * active
        elif product == 'ulsg':
            charge = cash[columns.index('pols_if')] / 8 * (decisions[labels.index('grace_mth')] > 0) * active
        else:
            charge = np.zeros(schema['T'])
            charge[2:] = 0.02 * cash[columns.index('premiums'),:-2] * active[2:]
        cash[columns.index('expenses')] += charge
        cash[columns.index('net_cf')] -= charge
        ref.require(np.isfinite(cash).all(), 'nonfinite raw result')
        stats = Counter(charged_months=int(np.count_nonzero(charge)), active_months=int(active.sum()),
                        withdrawals=int(np.count_nonzero(cash[columns.index('withdrawals')])))
        for key in model.code:
            info = cells[key].cache_info()
            stats.update(hits=info.hits, misses=info.misses)
        return cash, decisions, stats
    finally:
        cells.clear()


def read_report(report, values, n, columns, labels, horizon):
    shapes = dict(values=(n,len(columns),horizon), ids=(n,), flags=(n,), discrete=(n,len(labels),horizon))
    arrays = {}
    if report:
        ref.require({p.name for p in report.iterdir()} == {k+'.bin' for k in shapes}, 'report inventory')
    for key, shape in shapes.items():
        path = report/(key+'.bin') if report else values if key == 'values' else None
        if path:
            ref.require(path.stat().st_size == 8*np.prod(shape), 'report size', key)
            arrays[key] = np.memmap(path, dtype='<f8' if key == 'values' else '<i8', mode='r', shape=shape)
    return arrays


def compare(arrays, index, point_id, columns, cash, decisions):
    if 'ids' in arrays:
        ref.require(arrays['ids'][index] == point_id and arrays['flags'][index] == 0,
                    'wrong ID or flags', index)
        ref.require(np.array_equal(arrays['discrete'][index], decisions), 'decision mismatch', index)
    actual = arrays['values'][index]
    bad = ref.errors(cash, actual)
    for name in ('status', 'is_guar_active', 'grace_mth'):
        if name in columns:
            j = columns.index(name)
            bad[j] |= cash[j] != actual[j]
    if bad.any():
        j,t = np.argwhere(bad)[0]
        raise ValueError(('wrong result', point_id, columns[j], int(t), cash[j,t], actual[j,t]))


def raw_model(product, book):
    source = inputs(product)
    model = ref.Model(source, book, False)
    if product == 'ulsg':
        model.code['grace_expired'] = compile('def grace_expired(t): return grace_mth(t) >= grace_months',
                                              'grace_expired','exec')
    return model


def evaluate(book, case, count, report=None, values=None):
    product = CASES[case]
    schema = read(book/'results.json')
    columns, labels = layout(product, schema)
    model = raw_model(product, book)
    ids = array(book,'point_id')
    arrays = read_report(report, values, count, columns, labels, schema['T'])
    stats = Counter()
    digest = hashlib.sha256()
    for i in range(count):
        j = i % len(ids)
        cash, decisions, counts = project(model, product, schema, j, int(ids[j]))
        if arrays:
            compare(arrays, i, int(ids[j]), columns, cash, decisions)
        digest.update(cash.tobytes())
        stats.update(counts)
    ref.require(stats['charged_months'] > 0, 'dormant edit')
    if product == 'ulsg' and book != inputs(product):
        ref.require(stats['withdrawals'] > 0, 'dormant ULSG withdrawal')
    return dict(columns=columns, labels=labels, raw_cache_hit_fraction=stats['hits']/(stats['hits']+stats['misses']),
                raw_counts=dict(stats), expected_values_sha256=digest.hexdigest(),
                observed={k:sha(Path(a.filename)) for k,a in arrays.items()},
                status='full report matched' if report else 'values only matched' if values else 'oracle only')


def main():
    parser = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('action',choices=['prepare','inspect','oracle','verify'])
    parser.add_argument('destination',type=Path)
    parser.add_argument('--case',choices=CASES)
    parser.add_argument('--timing-size', action='store_true')
    parser.add_argument('--compare-cyclic', action='store_true',
                        help='also run the raw interpreter on the equally sized cyclic book')
    inputs_group = parser.add_mutually_exclusive_group()
    inputs_group.add_argument('--report',type=Path)
    inputs_group.add_argument('--values',type=Path)
    args = parser.parse_args()
    if args.action == 'verify':
        if not (args.case and (args.report or args.values)):
            parser.error('verify requires --case and --report or --values')
    elif args.report or args.values:
        parser.error('report inputs are only accepted for verify')
    if args.compare_cyclic and args.action not in ('oracle','verify'):
        parser.error('use --compare-cyclic with oracle or verify')
    for case in [args.case] if args.case else CASES:
        book = args.destination/case
        if args.action == 'prepare':
            generate(book, case, args.timing_size)
        result = inspect(book, case, args.timing_size)
        if args.action in ('oracle','verify'):
            result['diagnostic'] = evaluate(book, case, result['points'], args.report, args.values)
            if args.compare_cyclic:
                result['cyclic'] = evaluate(inputs(CASES[case]), case, result['points'])
        print(json.dumps(result,sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
