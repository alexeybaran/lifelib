"""Extra acceptance layer, restricted to the VA shipped CPU host."""
import hashlib,json,ast
import numpy as np
from experiment import RULES,read,digest
from strict.check import compare

def fingerprint(root,book):
    inputs={p.name:digest(p) for p in sorted((book/'data').glob('*.bin'))}
    sha=lambda obj:hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
    files={p.name:digest(p) for p in root.glob('*.json') if p.name!='raw.json'}
    return sha(inputs),sha([inputs,files,RULES,'cpp-f64'])

def instrument(root):
    p=root/'cpp/host/pilot.cpp'
    s=p.read_text()
    at='    write_outputs(out, book, N, totals.data(), res.data(), disc.data());'
    assert at in s
    p.write_text(s.replace(at,'''    if (shipped) write_i64(out + "/policy.bin", B->f_point_id, N);
'''+at,1))

def validate(book,root,m,s,raw,worker,disc):
    labels=RULES['discrete']['va']
    ref=np.zeros((23,22,735),dtype='<i8')
    ids=[]
    for i,length in enumerate(s['proj_len']):
        ns=m.policy(i)
        ids.append(ns['point_id']())
        for t in range(length):
            for j,k in enumerate(labels):
                if k!='wd_in_year': ref[i,j,t]=ns[k](t)
            if ns['is_active'](t):
                first=ns['t_of_month'](12*(ns['policy_year'](t)-1))
                # Independent prefix of the current annual withdrawal ledger.
                prior=first<ns['t_entry']() and ns['wd_this_year_init']()
                wd=prior or any(ns['is_wd_taken'](u) for u in range(max(first,ns['t_entry']()),t+1))
                if ns['is_wd_year'].__wrapped__.__code__.co_consts==(None,False): wd=False
                ref[i,labels.index('wd_in_year'),t]=wd
        ns.clear()
    observed=np.fromfile(root/'out/policy.bin','<i8').tolist()
    if ids!=observed or ids!=list(range(1,24)): raise ValueError('policy.bin order')
    result=dict(ids=observed,continuous=compare(raw,worker),decisions=compare(ref,disc))
    if any(result[k]['status']!='PASS' for k in ('continuous','decisions')): raise ValueError(result)
    return result
