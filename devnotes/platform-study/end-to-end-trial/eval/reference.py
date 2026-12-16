"""Generate references from unadjusted recursive definitions only."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import numpy as np
from books import BOOKS, VA, GOLD, PLATFORM, fixtures
import independent as oracle
from independent import e, Model, errors, require

PUBLIC = [f'{case}-{w}' for case in fixtures.CASES + ['h1','h2'] for w in fixtures.widths(case)]
CASES = ['base-2','amount2-2','annual-2','annual-3','myga-base','myga-transfer','ulsg-base'] + [
    x for x in PUBLIC if x not in ('base-2','amount2-2')]
PREFIX = oracle.ledger


def annual(src):
    head, tail = src.rsplit('    return False', 1)
    require(not tail.strip(), 'annual shape')
    return head + '''    if subaccount_count() == 3 and policy_year(t) == 1:
        return True
    return False
'''


def decisions(n, length, case):
    final, running = PREFIX(n, length, case)
    if n['subaccount_count']() == 3:
        # Derive first-year months from the duration clock, without policy_year.
        for t in range(length):
            if n['is_active'](t) and 0 <= t + n['duration_mth_init']() < 12:
                final[t] = True
    return final, running


@contextmanager
def use_ledger(fn):
    oracle.ledger = fn
    try:
        yield
    finally:
        oracle.ledger = PREFIX


def changed(root, book, schema, case):
    old = Model(root, book, False).project(schema, [])[0]
    obj = e.read(root/'formulas.json')
    c = obj['Projection']
    if case == 'annual':
        c['is_wd_year'] = annual(c['is_wd_year'])
    elif case == 'new1':
        c['expenses'] = c['expenses'].rstrip() + ' + (premium_charge(t) if t > 4 else 0.0)\n'
        c['premium_charge'] = 'def premium_charge(t): return (7 / 400) * premiums(t - 5)'
    elif case == 'new2':
        c['expenses'] = c['expenses'].rstrip() + ' + ((0.03 if 0.0 < premiums(t - 2) < 20000.0 else 0.02) * premiums(t - 2) if t >= 2 else 0.0)\n'
    else:
        raise ValueError(case)
    (root/'formulas.json').write_text(json.dumps(obj))
    m = Model(root, book, False)
    fields = e.RULES['discrete']['va'].copy()
    i = fields.index('wd_in_year')
    fields.pop(i)
    raw, d, _ = m.project(schema, fields)
    d = np.insert(d, i, 0, axis=1)
    with use_ledger(decisions if case == 'annual' else PREFIX):
        ids, diag, audit = oracle.consumers(m, schema, case, d)
        audit['truncated'] = oracle.truncated_ledger(m, case)
        audit['cash'] = oracle.independent_cash(m, schema, raw, case)
    delta = errors(old, raw)
    audit.update(changed=int(delta.sum()), policies=int(delta.any((1,2)).sum()),
                 pols_if_1_1=raw[0,0,1], source=e.digest(root/'formulas.json'))
    if case == 'annual':
        require((audit['changed'], audit['policies']) == ((0,0) if book == VA else (57380,10)), audit)
    else:
        lag = 5 if case=='new1' else 2
        idx = schema['quantities'].index
        x = old[:,idx('premiums'),:-lag]
        mask = (x>0)&(x<20000.)
        rate = .0175 if case=='new1' else .02+.01*mask
        amount = x*rate*d[:,fields.index('is_active'),lag:]
        expected = old.copy()
        expected[:,idx('expenses'),lag:] += amount
        expected[:,idx('net_cf'),lag:] -= amount
        require(not errors(expected,raw).any() and delta.any(), 'changed ledger', case)
        if case=='new2':
            require(mask.sum()==3, 'tier coverage')
        audit.update(fee_4_72=float(amount[3,72]),month=lag+72,fees=int((amount!=0).sum()))
    return raw, d, ids, audit, diag


def other(root, book, schema, product, case):
    cols = schema['quantities']
    shipped = np.fromfile(book/'results_shipped.bin','<f8').reshape(schema['points'],len(cols),schema['T'])
    expected = shipped.copy()
    path = root/'formulas.json'
    obj = e.read(path)
    c = obj['Projection']
    if product == 'ulsg':
        c['grace_expired'] = 'def grace_expired(t): return grace_months <= grace_mth(t)'
    elif case == 'transfer':
        c['expenses'] = c['expenses'].rstrip() + ' + (3 / 16) * pols_if(t)\n'
    path.write_text(json.dumps(obj))
    m = Model(root, book, False)
    fields = e.RULES['discrete'][product]
    raw, d, _ = m.project(schema, fields)
    if case == 'transfer':
        fee = .1875 * shipped[:, cols.index('pols_if')] * d[:,fields.index('is_active')]
        expected[:, cols.index('expenses')] += fee
        expected[:, cols.index('net_cf')] -= fee
        require(fee.any(), 'dormant transfer')
    require(not errors(expected,raw).any(), 'shipped-ledger', product, case)
    ids = [m.policy(i)['point_id']() for i in range(len(raw))]
    audit = dict(changed=int(errors(shipped,raw).sum()), source=e.digest(path))
    return raw,d,ids,audit,None


def fingerprint(book):
    files = [book/'data.json',*(book/'data').glob('*.bin')]
    return hashlib.sha256(json.dumps({f.name:e.digest(f) for f in files},sort_keys=True).encode()).hexdigest()


def generate(key):
    a,b = key.split('-')
    product = a if a in ('myga','ulsg') else 'va'
    book = PLATFORM / 'round2' / {'myga':'myga-inputs','ulsg':'unseen-inputs','va':'va-inputs'}[product]
    if b in ('3','4'):
        book = BOOKS / ('h2' if a=='h2' else b)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        for f in ('formulas.json','refs.json'):
            shutil.copy(book/f, root)
        schema = e.read(book/'results.json')
        if product != 'va':
            report = other(root, book, schema, product, b)
        elif key in PUBLIC:
            report = oracle.reference(root, book, schema, a)
        else:
            report = changed(root, book, schema, a)
        raw,disc,ids,audit,extra = report
        cols = schema['quantities'].copy()
        if extra is not None:
            raw = np.concatenate((raw,extra),axis=1)
            cols.extend(['lapse_wd_factor','bonus_pp'])
        require(np.isfinite(raw).all(), 'nonfinite')
        audit.update(key=key, inputs=fingerprint(book), refs=e.digest(root/'refs.json'), ids=ids,
                     columns=cols, labels=e.RULES['discrete'][product])
        arrays = dict(values=raw,discrete=disc,ids=np.array(ids,dtype='<i8'),flags=np.zeros(len(ids),'<i8'))
        audit['digests'] = {k:hashlib.sha256(v.tobytes()).hexdigest() for k,v in arrays.items()}
        np.savez(GOLD/(key+'.npz'), **arrays)
        line = json.dumps(audit,sort_keys=True)
        (GOLD/(key+'.json')).write_text(line)
        print(line, flush=True)


if __name__ == '__main__':
    GOLD.mkdir(parents=True,exist_ok=True)
    for key in sys.argv[1:] or CASES:
        generate(key)
