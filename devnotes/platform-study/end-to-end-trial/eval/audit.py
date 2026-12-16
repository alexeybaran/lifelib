"""Reconcile saved receipts offline. Does not regenerate the numerical reports."""
import hashlib
import json
from pathlib import Path
from check import HERE, exact_set, require, BOUNDARIES, FILES, CASES

DATA = HERE/'evidence'
ALL = CASES+['new1-2','new2-2']


def rows(path):
    return [json.loads(s) for s in path.read_text().splitlines() if s.startswith('{')]


def audit_reference():
    saved={}
    for file in ('oracle','change1','change2'):
        for line in (DATA/(file+'.jsonl')).read_text().splitlines():
            item=json.loads(line)
            key=item['key']
            require(key not in saved, 'duplicate oracle', key)
            saved[key]=(hashlib.sha256(line.encode()).hexdigest(),item)
    exact_set(ALL,list(saved))
    return saved


def observed(name,keys):
    reports=rows(DATA/(name+'.jsonl'))
    exact_set([(m,k) for k in keys for m in BOUNDARIES],[(r['mode'],r['key']) for r in reports])
    gold=audit_reference()
    results={}
    for row in reports:
        digest,reference=gold[row['key']]
        require(row['status']=='pass' and row['oracle']==digest and row['input']==reference['inputs'],'reference',row['key'])
        for field in ('ids','discrete','flags'):
            require(row['hashes'][field]==reference['digests'][field], field)
        if row['max_abs']==0:
            # +0 and -0 have different bytes. Match receipts rather than requiring identical signs.
            require(len(row['hashes']['values'])==64,'digest')
        results[row['mode'],row['key']]=row
    return results


def cs(name,logs,keys):
    checked=observed(name,keys)
    seen=[]
    for log in logs:
        image=None
        for line in rows(HERE.parent/'cs/evidence'/(log+'.log')):
            if 'image' in line:
                image=line
                continue
            key=line['key']
            mode=line['mode']
            row=checked[mode,key]
            seen.append((mode,key))
            require(image['recursive']==(mode=='recursive') and line['mvid'] and line['method'], 'JIT')
            for obs,prop in [('artifact','image'),('effective_source','source'),('plan','plan')]:
                require(row[obs]==image[prop].lower(),key,mode,obs)
            require(row['hashes']=={field:line[field].lower() for field in FILES},'report',mode,key)
    exact_set(list(checked),seen)
    print(json.dumps(dict(name=name,matched=len(seen),unique_images=len(set(r['artifact'] for r in checked.values())))))


def py():
    checked=observed('py-matrix',ALL)
    seen=[]
    for stem in ('third','repaired','matrix','reveal1','reveal2'):
        for build in rows(HERE.parent/'py'/(stem+'.jsonl')):
            if stem=='matrix' and build['case']=='ulsg-base' and 'failure' in build:
                require("KeyError: 'grace_expired'" in build['failure'],'unexpected ULSG failure')
                continue
            require('runs' in build,stem,build['case'])
            for result in build['runs']:
                hashes=dict(result['inputs'])
                hashes['data.json']=result['data']
                digest=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
                for mode in BOUNDARIES:
                    pair=mode,result['key']
                    receipt=checked[pair]
                    require(digest==receipt['input'],'input',pair)
                    require(receipt['hashes']==result[mode],'output',pair)
                    seen.append(pair)
    exact_set(list(checked),seen)
    print(json.dumps(dict(name='py-matrix',matched=len(seen))))


def jl(name,logs,keys):
    checked=observed(name,keys)
    seen=[]
    for stem in logs:
        for line in (HERE.parent/'jl/evidence'/(stem+'.log')).read_text().splitlines():
            if '\t' not in line:
                continue
            key,mode,world,*_,digest=line.split('\t')
            require(int(world)>0 and checked[mode,key]['hashes']['values']==digest,stem,key,mode)
            seen.append((mode,key))
    exact_set(list(checked),seen)
    print(json.dumps(dict(name=name,matched_continuous=len(seen))))


if __name__=='__main__':
    cs('cs-matrix',['cs3','csnew1','csnew2'],ALL)
    cs('cs-isolated',['csisolate3'],['amount2-2'])
    py()
    jl('jl-final',['jl5','jlnew2'],ALL)
