"""PoC 5 counterfactual books and independent cash and withdrawal ledgers."""

import json
from pathlib import Path
import shutil
import tempfile

import numpy as np


GUARD = 'regression-guard-2'
THRESHOLD = 'regression-threshold-2'
ANNUAL = 'regression-annual-2'
DISTINCT = 'distinct-new1-3'
LAG_EXTENSION = 'new3-2'
DORMANT_EXTENSION = 'new4-2'
ACTIVE_EXTENSION = 'new4-3'
EXTENSIONS = (LAG_EXTENSION, DORMANT_EXTENSION, ACTIVE_EXTENSION)
FAST_AMOUNT = 'fast-amount2-data'
FAST_LAG = 'fast-new1-data'
FAST_ALTERNATES = (FAST_AMOUNT, FAST_LAG)
EXTRA_INPUTS = {
    THRESHOLD + '-alternate': 'threshold-alternate',
    ANNUAL + '-alternate': 'annual-alternate',
    DISTINCT: 'distinct',
}
EXTRA = (GUARD, THRESHOLD, THRESHOLD + '-alternate', ANNUAL,
         ANNUAL + '-alternate', DISTINCT)


def copy_book(source, destination):
    destination.mkdir()
    shutil.copytree(source / 'data', destination / 'data')
    for name in ('data.json', 'formulas.json', 'refs.json', 'results.json'):
        shutil.copyfile(source / name, destination / name)


def raw_array(book, name, mode='r'):
    spec = json.loads((book / 'data.json').read_text())[name]
    return np.memmap(book / 'data' / (name + '.bin'),
                     dtype=np.dtype(spec['dtype']).newbyteorder('<'), mode=mode,
                     shape=tuple(spec['shape']), order='F')


def build(books, shipped, require):
    threshold = books / EXTRA_INPUTS[THRESHOLD + '-alternate']
    copy_book(shipped, threshold)
    target, = np.flatnonzero(raw_array(threshold, 'point_id') == 6)
    count = raw_array(threshold, 'policy_count', mode='r+')
    require(count[target] == 1, 'unexpected shipped exposure')
    count[target] = 2
    count.flush()

    annual = books / EXTRA_INPUTS[ANNUAL + '-alternate']
    copy_book(shipped, annual)
    tape = raw_array(annual, 'wd_amount_array', mode='r+')
    require(tape.shape[0] == 3 and tape[1, 8] == 0, 'unexpected withdrawal tape')
    tape[1, 8] = 100
    tape.flush()

    distinct = books / EXTRA_INPUTS[DISTINCT]
    copy_book(books / '3', distinct)
    schema_file = distinct / 'results.json'
    schema = json.loads(schema_file.read_text())
    points = schema['points']
    order = np.random.default_rng(504).permutation(points)
    specs = json.loads((distinct / 'data.json').read_text())
    for name, spec in specs.items():
        if spec.get('shape', [0])[0] == points:
            data = raw_array(distinct, name, mode='r+')
            data[:] = data[order]
            data.flush()
    schema['proj_len'] = [schema['proj_len'][i] for i in order]
    schema_file.write_text(json.dumps(schema))
    count = raw_array(distinct, 'policy_count', mode='r+')
    count *= .95 + .10 * np.arange(1, points + 1) / (points + 1)
    count.flush()
    ids = raw_array(distinct, 'point_id', mode='r+')
    ids[:] = 2**53 + order
    ids.flush()


def build_fast(books, shipped, require):
    destination = books / 'fast-data'
    copy_book(shipped, destination)
    row, = np.flatnonzero(raw_array(destination, 'point_id') == 6)
    counts = raw_array(destination, 'policy_count', mode='r+')
    tape = raw_array(destination, 'wd_amount_array', mode='r+')
    require(counts[row] == 1 and tape[1, 8] == 0, 'unexpected fast-bridge shipped inputs')
    counts[row] = 2
    tape[1, 8] = 100
    counts.flush()
    tape.flush()


def raw_report(model, schema, labels, oracle, predicate='base'):
    """Keep the raw annual decision and observable running prefix separate."""
    prefix_index = labels.index('wd_in_year')
    raw_labels = [name for name in labels if name != 'wd_in_year']
    values, discrete, _ = model.project(schema, raw_labels)
    discrete = np.insert(discrete, prefix_index, 0, axis=1)
    ids = np.empty(schema['points'], dtype='<i8')
    annual = np.zeros((schema['points'], schema['T']), dtype=bool)
    for row, months in enumerate(schema['proj_len']):
        cells = model.policy(row)
        ids[row] = cells['point_id']()
        for t in range(months):
            cells['net_cf'](t)
        year, prefix = oracle.ledger(cells, months, predicate)
        oracle.require(year.tolist() == [cells['is_wd_year'](t) for t in range(months)],
                       'raw annual decision and independent ledger differ', int(ids[row]))
        annual[row, :months] = year
        discrete[row, prefix_index, :months] = prefix
        cells.clear()
    return values, discrete, ids, annual


def edit(path, key):
    payload = json.loads(path.read_text())
    cells = payload['Projection']
    if key.startswith(GUARD) or key.startswith(THRESHOLD):
        condition = 't == 2'
        if key.startswith(THRESHOLD):
            condition += ' and premiums(t - 2) > 125000.0'
        cells['partial_fee'] = f'''def partial_fee(t):
    if t < 2:
        raise ValueError("outside fee domain")
    if {condition}:
        return 0.02 * premiums(t - 2)
    return 0.01 * premiums(t - 2)
'''
        cells['fee_helper'] = 'def fee_helper(t): return partial_fee(t) if t >= 2 else 0.0'
        charge = 'fee_helper(t)'
    elif key.startswith(ANNUAL):
        charge = '(1.0 if is_wd_year(t) else 0.0)'
    elif key in (DISTINCT, FAST_LAG):
        charge = '((7 / 400) * premiums(t - 5) if t >= 5 else 0.0)'
    elif key == FAST_AMOUNT:
        charge = '(premiums(t - 2) / 50 if t >= 2 else 0.0)'
    elif key == LAG_EXTENSION:
        charge = '(premiums(t - 13) / 80 if t >= 13 else 0.0)'
    elif key in (DORMANT_EXTENSION, ACTIVE_EXTENSION):
        charge = '(pols_if(t) / 8 if subaccount_count() == 3 and duration_mth(t) == 24 else 0.0)'
    else:
        raise ValueError(key)
    cells['expenses'] = f"{cells['expenses'].rstrip()} + {charge}\n"
    path.write_text(json.dumps(payload))


def fee_ledger(key, values, active, annual, columns):
    if key.startswith(ANNUAL):
        return (annual & active).astype('<f8')
    lag = {DISTINCT: 5, FAST_LAG: 5, LAG_EXTENSION: 13}.get(key, 2)
    premiums = values[:, columns.index('premiums'), :-lag]
    rates = np.full(premiums.shape, {5: 7 / 400, 13: .0125}.get(lag, .01))
    if key == FAST_AMOUNT:
        rates.fill(.02)
    if key.startswith(GUARD):
        rates[:, 0] = .02
    elif key.startswith(THRESHOLD):
        rates[:, 0] = np.where(premiums[:, 0] > 125000., .02, .01)
    fee = np.zeros(active.shape, dtype='<f8')
    fee[:, lag:] = premiums * rates * active[:, lag:]
    return fee


def generate(key, books, gold, p4):
    require, oracle, model = p4.require, p4.oracle, p4.Model
    book = books / EXTRA_INPUTS[key] if key in EXTRA_INPUTS else p4.VA
    if key == ACTIVE_EXTENSION:
        book = books / '3'
    if key in FAST_ALTERNATES:
        book = books / 'fast-data'
    schema = p4.e.read(book / 'results.json')
    schema['calls'] = schema.get('calls') or {name: [name] for name in schema['quantities']}
    for name in ('lapse_wd_factor', 'bonus_pp'):
        schema['quantities'].append(name)
        schema['calls'][name] = [name]
    columns = schema['quantities']
    labels = p4.e.RULES['discrete']['va']
    with tempfile.TemporaryDirectory(dir=gold.parent) as tmp:
        root = Path(tmp)
        for name in ('formulas.json', 'refs.json'):
            shutil.copyfile(book / name, root / name)
        base = model(root, book, False)
        old, disc, ids, annual = raw_report(base, schema, labels, oracle)
        edit(root / 'formulas.json', key)
        actual, decisions, observed, annual_after = raw_report(
            model(root, book, False), schema, labels, oracle)
        source = p4.e.digest(root / 'formulas.json')
    require(np.array_equal(ids, observed), 'IDs changed')
    require(np.array_equal(disc, decisions) and np.array_equal(annual, annual_after), 'decisions changed')
    active = disc[:, labels.index('is_active')].astype(bool)
    if key in (DORMANT_EXTENSION, ACTIVE_EXTENSION):
        fee = np.zeros_like(annual, dtype='<f8')
        for i, duration in enumerate(raw_array(book, 'duration_mth')):
            month = 24 - duration
            cells = base.policy(i)
            if cells['subaccount_count']() == 3 and 0 <= month < schema['T'] and active[i, month]:
                fee[i, month] = old[i, columns.index('pols_if'), month] / 8
            cells.clear()
        require(bool(fee.any()) == (key == ACTIVE_EXTENSION), 'dormant helper activation')
    else:
        fee = fee_ledger(key, old, active, annual, columns)
    expenses, net = columns.index('expenses'), columns.index('net_cf')
    expected = old.copy()
    expected[:, expenses] += fee
    expected[:, net] -= fee
    require(not p4.errors(expected, actual).any(), 'fee ledger differs', key)
    witness = {}
    if key == GUARD:
        with np.load(gold / 'guard-2.npz', allow_pickle=False) as guard:
            delta = p4.errors(guard['values'], actual)
        require((int(delta.sum()), int(delta.any((1, 2)).sum())) == (16, 8), 'visible guard coverage')
        witness = dict(changed_against_guard=16, policies_against_guard=8)
    if key.startswith(THRESHOLD):
        row, = np.flatnonzero(ids == 6)
        premium = old[row, columns.index('premiums'), 0]
        if key.endswith('-alternate'):
            require(premium == 200000. and fee[row, 2] == 4000., 'threshold did not activate')
            require(np.isclose(actual[row, expenses, 2], 4033.2570675057664, rtol=0, atol=1e-8),
                    'alternate threshold expense')
            require(np.isclose(actual[row, net, 2], -3462.7006102851346, rtol=0, atol=1e-8),
                    'alternate threshold net')
        else:
            require(not (old[:, columns.index('premiums'), 0] > 125000.).any(), 'shipped threshold')
        witness = dict(point=6, month=2, opening_premium=premium, fee=fee[row, 2],
                       expenses=actual[row, expenses, 2], net_cf=actual[row, net, 2])
    if key == ANNUAL + '-alternate':
        row, = np.flatnonzero(ids == 4)
        require((fee[row, :12] == 1).all(), 'future withdrawal lost earlier charges')
        prefix = disc[row, labels.index('wd_in_year'), :12]
        require((prefix[:8] == 0).all() and (prefix[8:] == 1).all(), 'unexpected withdrawal prefix')
        witness = dict(point=4, months=list(range(12)), fees=fee[row, :12].tolist(),
                       running_prefix=prefix.tolist())
    if key == LAG_EXTENSION:
        row, = np.flatnonzero(ids == 4)
        require(np.isclose(fee[row, 85], 19324.641075617797 / 80, rtol=0, atol=1e-8),
                'long-lag witness')
        witness = dict(point=4, premium_month=72, expense_month=85, fee=fee[row, 85])
    if key in (DORMANT_EXTENSION, ACTIVE_EXTENSION):
        witness = dict(events=[dict(point=int(ids[i]), month=int(t), charge=float(fee[i, t]))
                               for i, t in np.argwhere(fee)])
    if key in FAST_ALTERNATES:
        row, = np.flatnonzero(ids == 6)
        month = 2 if key == FAST_AMOUNT else 5
        opening = old[row, columns.index('premiums'), 0]
        require(opening == 200000 and np.isclose(fee[row, month], 4000 if month == 2 else 3500),
                'alternate premium charge did not activate')
        witness = dict(point=6, month=month, opening_premium=opening, fee=fee[row, month],
                       expenses=actual[row, expenses, month], net_cf=actual[row, net, month])
    changed = p4.errors(old, actual)
    arrays = dict(values=actual, discrete=decisions, ids=ids, flags=np.zeros(len(ids), '<i8'))
    metadata = dict(key=key, inputs=p4.fingerprint(book), source=source, columns=columns,
                    labels=labels, ids=ids.tolist(), changed=int(changed.sum()),
                    changed_policies=int(changed.any((1, 2)).sum()), witness=witness,
                    horizons=len(set(schema['proj_len'])),
                    digests={k: p4.hashlib.sha256(v.tobytes()).hexdigest() for k, v in arrays.items()})
    np.savez(gold / (key + '.npz'), **arrays)
    (gold / (key + '.json')).write_text(json.dumps(metadata, sort_keys=True))
    return metadata
