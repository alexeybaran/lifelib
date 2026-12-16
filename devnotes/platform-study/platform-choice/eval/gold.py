"""PoC 6 evaluator. Run separately from candidates after P5 reference."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

STUDY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(STUDY / 'end-to-end-trial/eval'))
from check import hashed
from reference import Model, e, errors, fingerprint, oracle, require

VA_HASH = '210e8d57f13a198d33f01644eb4bd25952065dbc8c0cb15bab1eddb6bf7ec25f'
EDITS = {
    'U1': ('expenses', 'return acquisition + maintenance * pols_if(t)',
           ' + (0.015625 * commissions(t-3) if t >= 4 else 0.0)'),
    'U2': ('expenses', 'premiums(t - 2) * 0.02',
           '(premiums(t - 2) * 0.01375 + (0.625 if premiums(t - 2) > 0 else 0.0))'),
    'M-forward': ('commissions', 'return comm_rate_acq * premiums(t)', ' + .01 * expenses(t)'),
    'M-reverse': ('expenses', 'return acquisition + maintenance * pols_if(t)', ' + .01 * commissions(t)'),
    'V-upstream': ('premiums', 'return premium_pp(t) * pols_if(t)', ' * 1.01'),
    'V-start': ('expenses', 'if t >= 2 else', 'if t >= 3 else')
}


def ledger(case, base, active, index):
    expected = base.copy()
    net = expected[:, index('net_cf')]
    if case == 'U1':
        target = 'expenses'
        delta = np.zeros_like(net)
        delta[:, 4:] = base[:, index('commissions'), 1:-3] * active[:, 4:] / 64
    elif case.startswith('M'):
        source, target = 'expenses', 'commissions'
        if case == 'M-reverse':
            source, target = target, source
        delta = base[:, index(source)] * .01
        if case == 'M-forward':
            require(abs(float(delta.sum()) - 31.3629479326) < 1e-9, 'forward checksum')
        else:
            delta *= active
    else:
        target = 'expenses'
        premium = base[:, index('premiums')]
        delta = np.zeros_like(premium)
        if case == 'U2':
            delta[:, 2:] = -premium[:, :-2] / 160 + .625 * (premium[:, :-2] > 0)
        elif case == 'V-upstream':
            increase = premium * .01
            expected[:, index('premiums')] += increase
            net += increase
            delta[:, 2:] = increase[:, :-2] * .02
        else:
            delta[:, 2] = -premium[:, 0] * .02
        delta *= active
    expected[:, index(target)] += delta
    net -= delta
    return expected, float(delta.sum())


def generate(gold, case, root):
    va = case.startswith('V') or case == 'U2'
    product = 'va' if va else 'myga'
    prior = 'amount2-2' if va else 'myga-base'
    book = STUDY / 'round2' / (product + '-inputs')
    schema = e.read(book / 'results.json')
    audit = e.read(gold / (prior + '.json'))
    require(audit['inputs'] == fingerprint(book), 'baseline input drift')
    with np.load(gold / (prior + '.npz')) as file:
        baseline = dict(file)
    for name, array in baseline.items():
        require(hashed(array) == audit['digests'][name], 'baseline drift', name)
    base = baseline['values']
    if va:
        require(hashed(base) == VA_HASH, 'amount2-2 digest')
    else:
        shipped = np.fromfile(book / 'results_shipped.bin', '<f8').reshape(14, 16, 495)
        require(not errors(shipped, base).any(), 'MYGA base differs from shipped')
        base = shipped

    for name in ('refs.json', 'formulas.json'):
        shutil.copyfile(book / name, root / name)
    if va:
        oracle.edit(root, 'amount2')
    path = root / 'formulas.json'
    obj = e.read(path)
    cell, old, suffix = EDITS[case]
    new = suffix if case in ('V-start', 'U2') else old + suffix
    source = obj['Projection'][cell]
    require(source.count(old) == 1, case, 'source drift')
    obj['Projection'][cell] = source.replace(old, new)
    path.write_text(json.dumps(obj))

    model = Model(root, book, False)
    labels = e.RULES['discrete'][product]
    fields = [k for k in labels if k != 'wd_in_year']
    raw, disc, _ = model.project(schema, fields)
    if va:
        disc = np.insert(disc, labels.index('wd_in_year'), 0, axis=1)
        ids, consumers, _ = oracle.consumers(model, schema, 'amount2', disc)
        raw = np.concatenate((raw, consumers), axis=1)
    else:
        ids = [model.policy(i)['point_id']() for i in range(len(raw))]
    require(np.array_equal(ids, baseline['ids']), 'ID drift')
    require(np.array_equal(disc, baseline['discrete']), 'decision drift')
    columns = audit['columns']
    expected, fee = ledger(case, base, disc[:, labels.index('is_active')], columns.index)
    require(not errors(expected, raw).any(), 'independent ledger', case)
    delta = errors(base, raw)
    counts = int(delta.sum()), int(delta.any(axis=(1, 2)).sum())
    require(counts[0] > 0, 'dormant edit')
    if case.startswith('V'):
        require(counts == ((48, 11) if case == 'V-upstream' else (16, 8)), case, counts)
    arrays = dict(values=raw, discrete=disc, ids=np.asarray(ids, '<i8'),
                  flags=np.zeros(len(ids), '<i8'))
    row = dict(key=case, inputs=fingerprint(book), columns=columns, labels=labels, ids=ids,
               refs=e.digest(root / 'refs.json'), source=e.digest(path), edit=[cell, old, new],
               changed=counts[0], policies=counts[1], fee_delta=fee, ledger=hashed(expected),
               digests={k: hashed(v) for k, v in arrays.items()})
    np.savez(gold / (case + '.npz'), **arrays)
    line = json.dumps(row, sort_keys=True)
    (gold / (case + '.json')).write_text(line)
    print(line, flush=True)


if __name__ == '__main__':
    for key in sys.argv[2:] or EDITS:
        with tempfile.TemporaryDirectory() as work:
            generate(Path(sys.argv[1]) / 'gold', key, Path(work))
