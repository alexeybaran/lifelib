"""Extra reports from the raw formula interpreter, independent of the workers."""
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

STUDY = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(STUDY / d / 'eval') for d in ('end-to-end-trial','native-performance-recovery')]
import reference as ref
import regressions as reg
from check import hashed

EXTRA = json.loads(Path(__file__).with_name('freeze.json').read_text())['cases'][48:]
ALIASES = {'V-elif': reg.GUARD, 'V-elif-threshold': reg.THRESHOLD,
           'V-elif-threshold-alt': reg.THRESHOLD + '-alternate', 'S-restore': 'ulsg-base'}


def book_for(root, case):
    if case.startswith('S-'):
        if case in ('S-alt','S-fee-alt'):
            return root/'books/withdrawal'
        return STUDY/'round2/unseen-inputs'
    if case.endswith('-alt'):
        return root/'books'/('threshold-alternate' if 'threshold' in case else 'annual-alternate')
    return ref.VA


def generate(root, case, work):
    gold = root/'gold'
    book = book_for(root, case)
    if case in ALIASES:
        prior = gold/ALIASES[case]
        meta = ref.e.read(prior.with_suffix('.json'))
        ref.require(meta['inputs'] == ref.fingerprint(book), 'alias book')
        shutil.copyfile(prior.with_suffix('.npz'), gold/(case+'.npz'))
        return dict(meta, key=case, equivalent=ALIASES[case])
    for name in ('refs.json','formulas.json'):
        shutil.copyfile(book/name, work/name)
    schema = ref.e.read(book/'results.json')
    cols = schema['quantities']
    path = work/'formulas.json'
    obj = ref.e.read(path)
    cells = obj['Projection']
    if case.startswith('S-'):
        labels = ref.e.RULES['discrete']['ulsg']
        cells['grace_expired'] = 'def grace_expired(t): return grace_mth(t) >= grace_months'
        path.write_text(json.dumps(obj))
        model = ref.Model(work,book,False)
        if case == 'S-tax':
            model.refs['premium_tax_rate'] = 1/64
        if case == 'S-grace':
            model.refs['grace_months'] = 3
        values, disc, _ = model.project(schema,labels)
        ids = np.fromfile(book/'data/point_id.bin','<i8')
        if case.startswith('S-fee'):
            fee = values[:,cols.index('pols_if')] / 8 * (values[:,cols.index('grace_mth')] > 0)
            ref.require(np.count_nonzero(fee)==13, 'grace charges')
            values[:,cols.index('expenses')] += fee
            values[:,cols.index('net_cf')] -= fee
    else:
        labels = ref.e.RULES['discrete']['va']
        for field in ('lapse_wd_factor','bonus_pp'):
            cols.append(field)
            schema['calls'][field] = [field]
        current = case.startswith('V-current')
        if current:
            cells['is_wd_year'] = 'def is_wd_year(t): return is_active(t) and is_wd_taken(t)'
            path.write_text(json.dumps(obj))
        model = ref.Model(work,book,False)
        values,disc,ids,annual = reg.raw_report(model,schema,labels,ref.oracle,
                                                'current' if current else 'base')
        fee = annual & disc[:,labels.index('is_active')].astype(bool)
        condition = 'is_wd_year(t)'
        if not current:
            condition += ' and (policy_year(t) == 1 or not is_anniv(t))'
            for i,n in enumerate(schema['proj_len']):
                ns = model.policy(i)
                for t in range(n):
                    if ns['is_anniv'](t) and ns['policy_year'](t) != 1:
                        fee[i,t] = False
                ns.clear()
        cells['expenses'] = cells['expenses'].rstrip() + f' + (1.0 if {condition} else 0.0)'
        path.write_text(json.dumps(obj))
        actual,decisions,observed,predicate = reg.raw_report(
            ref.Model(work,book,False),schema,labels,ref.oracle,'current' if current else 'base')
        values[:,cols.index('expenses')] += fee
        values[:,cols.index('net_cf')] -= fee
        ref.require(not ref.errors(values,actual).any() and np.array_equal(disc,decisions)
                    and np.array_equal(ids,observed) and np.array_equal(predicate,annual),'fee ledger')
    arrays = dict(values=values,discrete=disc,ids=ids,flags=np.zeros_like(ids))
    np.savez(gold/(case+'.npz'), **arrays)
    return dict(key=case,inputs=ref.fingerprint(book),columns=cols,labels=labels,ids=ids.tolist(),
                source=ref.e.digest(path), digests={k:hashed(v) for k,v in arrays.items()})


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    for case in sys.argv[2:] or EXTRA:
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            if case == 'S-alt':
                changed = book_for(root,case)
                if not changed.exists():
                    reg.copy_book(book_for(root,'S-fee'),changed)
                    i, = np.flatnonzero(reg.raw_array(changed,'point_id')==1)
                    wd = reg.raw_array(changed,'wd_pp','r+')
                    ref.require(wd[i]==0,'withdrawal')
                    wd[i]=100
                    wd.flush()
            row = generate(root,case,Path(tmp))
            line = json.dumps(row,sort_keys=True)
            (root/'gold'/(case+'.json')).write_text(line)
            print(line,flush=True)
