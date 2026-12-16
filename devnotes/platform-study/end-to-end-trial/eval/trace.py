"""Direct policy-month attribution with a zero-threshold inactive tier as control."""
import json
import numpy as np
from books import GOLD
from reference import require, errors


def outputs(key):
    with np.load(GOLD/(key+'.npz')) as archive:
        return archive['values']


def main():
    before=outputs('base-2')
    standard=outputs('amount2-2')
    for key,lag,threshold in [('new1-2',5,0),('amount2-2',2,0),('new2-2',2,20000)]:
        actual=outputs(key)
        prev=before if lag==5 else standard
        with np.load(GOLD/'base-2.npz') as data:
            active=data['discrete'][:,1,lag:].astype(bool)
        x=before[:,2,:-lag]
        mask=active&(x>0)&(x<threshold)
        fees=(.0175 if lag==5 else np.where(mask,.03,.02))*x*active
        ledger=before.copy()
        ledger[:,12,lag:]+=fees
        ledger[:,13,lag:]-=fees
        require(not errors(ledger,actual).any(), 'fee ledger', key)
        delta=errors(prev,actual)
        p,t=3,72+lag
        print(json.dumps(dict(key=key, threshold=threshold, tier_count=int(mask.sum()),
                    tier_events=[(int(i+1),int(j+lag)) for i,j in np.argwhere(mask)],
                    changed_vs_base_or_standard=int(delta.sum()), policy=p+1, t=t,
                    premium=x[p,t-lag], fee=fees[p,t-lag], expenses=actual[p,12,t],
                    net_cf_before=before[p,13,t], net_cf=actual[p,13,t])))


if __name__=='__main__':
    main()
