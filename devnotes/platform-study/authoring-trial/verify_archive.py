"""Integrity, expected set and acceptance count checks, independent of temporary paths."""
import json
import hashlib
from pathlib import Path
from collections import Counter

def check(ok,detail):
    if not ok: raise ValueError(detail)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    return json.loads(p.read_bytes())

base=Path(__file__).resolve().parent
manifest=read(base/'manifest.json')
check(digest(base/'holdouts.py')==manifest['holdouts_sha256'],'holdout')
check(digest(base/'transfer/transfer.py')=='f7073c6e1e97da0f3ac9e628858d2d4604b54a7a64dfff7a3c953741b579333d','transfer')
public=[c+'-2' for c in manifest['cases'].split()]+['quarter-3','quarterdoc-3','credit-3','credit-4']
def required(books):
    return Counter((r,b) for r in ('py','cs','jl') for b in books)

def counts(x,native=False):
    for k,n in [('continuous',338100),('discrete',371910)]+([] if native else [('consumers',33810)]):
        check(x[k]['count']==n and x[k]['mismatches']==0,(k,x[k]))
    check(x['ids']==list(range(1,24)),'identity')

for key,books in [('public',public),('h1',['h1-2']),('h2',['h2-2','h2-3'])]:
    p=base/'evidence'/key
    index=read(p/'accepted.json')
    check(index['status']=='pass' and Counter(map(tuple,index['runs']))==required(books),key)
    for name,value in index['files'].items(): check(digest(p/(name+'.json'))==value,name)
    for route,b in index['runs']:
        case=b.split('-')[0]
        record=read(p/f'{route}-{case}.json')
        native=read(p/f'native-{route}-{b}.json')['stats']
        counts(native,True)
        run,=[x for x in record['runs'] if x['key']==b]
        counts(run)
        check(native['reference']==run['reference'] and run['worker']['ok']
              and not run['worker']['errors']['flags'] and run['worker']['precision']=='f64',b)
    if key!='public':
        reps=read(p/'public-repeat.json')
        check(Counter((r['route'],r['key']) for r in reps['runs'])==required(public),'repeat')
        check(len(reps['native'])==63,'native repeat')
        for row in reps['runs']: counts(row)
        for row in reps['native']: counts(row,True)
    print(key,len(index['runs']),'pairs')
