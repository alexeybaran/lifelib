"""Consume the historical 1 bp control only after it has run. No schedule generation."""
import json
import hashlib
import sys
from pathlib import Path

import numpy as np
from probe import assets, State, check, scalar, batch, trade, settlement, errors


def collect(folder, name, shape):
    path = folder / (name + '.bin')
    assert path.stat().st_size == 8*np.prod(shape)
    return np.fromfile(path,dtype='<f8').reshape(shape)


def compare(output):
    inputs = Path(__file__).resolve().parents[2] / 'round2/pilot-inputs/dv01'
    r = json.loads((inputs / 'report.json').read_text())
    ids = r['ids']
    assert len(set(ids)) == len(ids) == 14
    assert r['months'] == [-1,11,23] and r['keys'] == list(range(12))
    ref = np.array([[[float.fromhex(r['liability_pv'][f'{m},{i},{k}']) for k in [-1]+r['keys']]
                     for m in r['months']] for i in ids])
    pv = collect(output,'liability_pv',(14,3,13))
    check(ref,pv)
    assert np.all(abs(ref-pv) <= abs(ref)*1e-12)
    dv = collect(output,'dv01',(3,12))
    cs = collect(output,'cs01',(3,12))
    expected = collect(inputs,'report_dv01',(3,12))
    check(expected,dv)
    check(collect(inputs,'report_cs01',(3,12)),cs)
    check(pv[:,:,0:1].sum(axis=0)-pv[:,:,1:].sum(axis=0),dv)
    check(ref[:,:,0:1]-ref[:,:,1:],pv[:,:,0:1]-pv[:,:,1:])
    # Test strategy separate from funding. The real liability book is a risk target,
    # with no liability settlements taken out of the hedge account.
    states = [State(cash=200000.),State(cash=200000.)]
    history = []
    for i,close in enumerate(r['months']):
        decisions = []
        for j,target in enumerate((expected[i],dv[i])):
            px = batch(assets,close,1) if j else np.array([scalar(x,close,1) for x in assets])
            prev = states[j]
            s = trade(prev,px,target,vector=bool(j))
            delta = np.subtract(s.lots,prev.lots)
            decisions.append(dict(close=close,holdings=s.lots,trade=delta.tolist(),
                                  basis=s.cost, cash=s.cash,turnover=float(abs(delta) @ abs(px[:,0])),
                                  residuals=(s.lots @ px[:,1:13]-target).tolist()))
            states[j] = State(s.lots,s.cost,s.cash+sum(h*settlement(x,close) for x,h in zip(assets,s.lots)))
        left,right = decisions
        for key in ('holdings','trade'):
            assert left[key] == right[key]
        for key in ('basis','cash','turnover','residuals'):
            check(left[key],right[key])
        history.append(right)
    print(json.dumps(dict(status='PASS',scope='historical shipped 1 bp plus synthetic hedge',
                          policy_order_from_reference=ids,history=history,
                          files={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in output.glob('*.bin')},
                          n=len(errors), absolute_p50_p95_max=np.percentile(errors,[50,95,100]).tolist())))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    compare(Path(sys.argv[1]))
