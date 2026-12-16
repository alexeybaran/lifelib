"""Concurrent raw sessions and independent accounting identity."""
from regression import *
import concurrent.futures,threading,hashlib
barrier=threading.Barrier(2)
def session(index):
    with tempfile.TemporaryDirectory(dir=e.HERE/'build') as d:
        root=Path(d)
        cfg,book,s=e.stage(root,'va','base')
        p=root/'formulas.json'
        obj=e.read(p)
        c=obj['Projection']
        original=c['phi_glwb_vix']
        refs=e.read(root/'refs.json')
        history=[]
        for i in range(100):
            amount=.0125 if index==0 or i in [0,2,99] else .0135
            changed=index==1 and 3<=i<99
            c['phi_glwb_vix']=original.replace('return phi_glwb_curr','return phi_glwb_curr + 0.001',1) if changed else original
            refs['refs']['phi_glwb_curr']['value']=amount.hex()
            (root/'refs.json').write_text(json.dumps(refs))
            p.write_text(json.dumps(obj))
            barrier.wait(timeout=20)
            raw=Model(root,book,False)
            ns=raw.policy(5)
            assert ns['point_id']()==6 and ns['is_fee_reset_vix']() and ns['contract_quarter'](2)==1
            q=lambda name: ns[name](2)
            value=q('net_cf')
            ledger=q('premiums')+q('asset_charges')+q('fees_glwb')+q('fees_gmdb')+q('maint_fees')-q('withdrawals')-q('glwb_payments')-sum(ns['claims'](2,ns[k]) for k in ('DEATH','LAPSE','MATURITY'))-q('expenses')-q('commissions')-q('premium_taxes')
            assert abs(value-ledger)<1e-8 and q('phi_glwb')==amount+.001*changed
            history.append(dict(iteration=i,source=e.digest(p),refs=e.digest(root/'refs.json'),id=6,month=2,quarter=1,branch='vix',assumption=amount,rate=q('phi_glwb'),net_cf=value,manual=ledger,lines={k:[(n,t.strip()) for n,t in enumerate(c[k].splitlines(),1) if 'return ' in t and not t.strip().startswith('#')] for k in ['net_cf','phi_glwb','phi_glwb_vix']}))
            ns.clear()
        assert history[0]['net_cf']==history[-1]['net_cf']
        return history
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    a,b=pool.map(session,[0,1])
assert len(set(x['net_cf'] for x in a))==1 and a[1]['net_cf']!=b[1]['net_cf'] and a[-1]['net_cf']==b[-1]['net_cf']
print(json.dumps([[s[i] for i in (0,1,2,3,99)] for s in (a,b)],indent=2))
