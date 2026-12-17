"""External inspection only. Compare the three generated loop plans."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys


def plan(source, cells, delays):
    return dict(sha256=hashlib.sha256(source).hexdigest(),
                count=len(cells),instances=dict(Counter(name for name,_ in cells)),
                delay_counts=dict(Counter(delay for _,delay in cells)),outputs=delays)


def compare(py, cs, jl, *, width=20, diagnostics=()):
    p,c,j = (Path(f).read_bytes() for f in (py,cs,jl))
    model = json.loads(p)
    quantities = sorted(model['quantities'],key=lambda x:x['index'])
    if [q['index'] for q in quantities]!=list(range(len(quantities))) or [q['name'] for q in quantities[width:]]!=list(diagnostics):
        raise ValueError('unexpected quantity indices or diagnostics')
    quantities = quantities[:width]
    columns = [q['name'] for q in quantities]
    if len(columns)!=width or len(set(columns))!=width:
        raise ValueError('unexpected benchmark width')
    a = plan(p,[(x['name'],x['delay']) for x in model['month']['cells']],
             [q['delay'] for q in quantities])
    native = json.loads(c)
    order = native['schedule']['order']
    b = plan(c,[(x['method'].split('(')[0].split('.')[-1],x['Delay']) for x in order],
             native['pilot']['outputDelays'])
    text = j.decode()
    line, = [l for l in text.splitlines() if 'const SCHEDULE_PLAN =' in l]
    phases = re.findall(r'\(Instance\(:(\w+), \([^)]*\)\), (\d+), -?\d+, \d+, \(field',line)
    offsets = {}
    for d,index,q in re.findall(r'values\[\(tick - (\d+)\) \+ 1, (\d+), i\] = qv\[(\d+)\]',text):
        if index != q or offsets.setdefault(int(q),int(d)) != int(d):
            raise ValueError('different delays in boundary and interior')
    if len(offsets)!=width or len(b['outputs'])!=width:
        raise ValueError('missing report writes')
    f = plan(j,[(name,int(d)) for name,d in phases],[offsets[i] for i in range(1,width+1)])
    dense = re.search(r'const DENSE_SKIPPED = (\d+)',text)
    f['skipped']=int(dense[1]) if dense else 0
    return dict(columns=columns,P=a,C=b,J=f)


if __name__=='__main__':
    print(json.dumps(compare(*sys.argv[1:]),sort_keys=True,indent=2))
