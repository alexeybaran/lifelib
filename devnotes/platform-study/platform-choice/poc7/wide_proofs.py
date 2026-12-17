"""Reinspect full reports and the exact six-revision wide benchmark builds."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

import manifest
import migration
import trial
from wide_screen import shipped,check_width,key,load
BASES={v[0] for v in manifest.books.values()}


def capture(root,spec):
    route,case,mode=key(spec)
    proof=shipped(root,spec)
    check_width(spec,proof)
    full=trial.inspect(root,route,case,mode)
    if full['status']!='pass':
        raise ValueError((key(spec),full.get('reason')))
    record=dict(spec,validation=proof,full=full,source=migration.verify_mode(root,spec),
                dependencies=migration.verify_backend(root,spec))
    work=root/'portfolio'/case/route/mode
    if route=='J':
        files=list((work/'runs').glob('*/artifacts/report.jl'))
        digests={hashlib.sha256(f.read_bytes()).hexdigest() for f in files}
        if len(digests)!=1:
            raise ValueError('inconsistent Julia emission')
        text=files[0].read_text()
        record['emission']=digests.pop()
        record['powers']=len(re.findall(r'scheduled_power\(p, [0-9]+,',text))
        if mode=='cpu':
            items=re.findall(r'\(id = (\d+), inputs = (\d+), ring = ([01]), lag = (\d+)\)',text)
            record.update(steps=len(items),inputs=sum(int(x[1]) for x in items),
                          rings=sum(int(x[2]) for x in items),wide='SCHEDULE_WIDE = true' in text)
        else:
            record['backend']=re.search(r'RECURSIVE_BACKEND = :(\w+)',text)[1]
    if route=='C':
        generated,=(work/'artifacts'/mode).glob('*/Generated.cs')
        source=generated.read_text()
        record['emission']=hashlib.sha256(generated.read_bytes()).hexdigest()
        if mode=='cpu':
            hot=source.split('private long HotLoop(',1)[1].split('private void BoundaryTick(',1)[0]
            record.update(tick_guards=hot.count('if (tick'),calls=len(re.findall(r'HotStep\d+\(',hot)),
                          boundary='private void BoundaryTick(' in source)
        else:
            plan=json.loads(generated.with_name('plan.json').read_text())
            record.update(inline=len(plan['inlineSafe']),epochs=sum(x.get('storage')=='direct-epoch' for x in plan['layout']))
    if root.name=='turbo-handover':
        record['variant']=root.name
        if route=='C' and mode=='cpu':
            record['constants']=len(re.findall(r'private \w+ policyConstant_',source))
            record['inlined']=len(set(re.findall(r'finishPhase(\d+):',source)))
        if route=='J':
            record['split_cells']=len(set(re.findall(r'function var"(#selector#[^"]+)"',text)))
            record['invariants']=len(set(re.findall(r'#scheduled_invariant_(\d+)',text)))
            record['turbo']='SCHEDULE_TURBO = true' in text
    return record


def selection(edited=False,turbo=False):
    for r in manifest.timing:
        if r['workers']!=1:
            continue
        if turbo:
            if r['route']=='J' and r['case']!='ulsg-base':
                continue
            if r['route']=='P' and r['mode']=='cpu':
                continue
        elif not edited and r['case'] not in BASES:
            continue
        yield r


def audit(rows,edited=False,turbo=False):
    expected={key(r):r for r in selection(edited,turbo)}
    for row in rows:
        k=key(row)
        spec=expected.pop(k)
        if any(row[name]!=v for name,v in spec.items()):
            raise ValueError(('wrong workload',k))
        full=row['full']
        width=row['validation']
        primary=check_width(spec,width)
        source={'P':'effective.json','C':'Source.cs','J':'revision.jl'}[row['route']]
        if (row['source']!=primary['artifacts'][source] or full['artifacts'][source]!=row['source']
                or key(full)!=k or full['status']!='pass'):
            raise ValueError(('wrong model',k))
        for name in ('input','oracle','ids','discrete','flags','values'):
            if full[name]!=primary[name]:
                raise ValueError((k,name))
        for name in ('ids','discrete','flags'):
            if full['hashes'][name]!=primary['hashes'][name]:
                raise ValueError((k,name))
        if turbo:
            if row.get('variant')!='turbo-handover':
                raise ValueError(('wrong variant',k))
            if row['route']=='P' and width['wide']['variant']!='pooled-gather':
                raise ValueError(('wrong gather',k))
            if row['route']=='C' and row['mode']=='cpu' and not (row['constants'] and row['inlined']):
                raise ValueError(('no policy specialization',k))
            if row['route']=='J' and not (row['turbo'] and row['invariants'] if row['mode']=='cpu' else row['split_cells']):
                raise ValueError(('missing Julia optimization',k))
        if row['route']=='C':
            if row['source']!=width['source'] or width['worker']['image'].lower()!=width['artifact']:
                raise ValueError(('wrong C# worker',k))
            if row['mode']=='cpu':
                stats=width['worker']['handover']
                if stats['runs']!=full['ids'] or stats['fallbacks']:
                    raise ValueError(('C# replay',k))
            elif not row['epochs']:
                raise ValueError(('missing direct cache',k))
        if row['route']=='J' and row['mode']=='cpu':
            if full['audit']['demand_cell_methods'] or not row['wide'] or not row['steps']:
                raise ValueError(('unproved Julia schedule',k))
        if row['route']=='P' and not width.get('wide'):
            raise ValueError(('missing generator variant',k))
    if expected:
        raise ValueError(('missing workers',sorted(expected)))
    return len(rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--edited',action='store_true')
    parser.add_argument('--turbo',action='store_true',help='check six P gathers, twelve C# workers and two ULSG Julia workers')
    parser.add_argument('--check',action='store_true')
    a=parser.parse_args()
    if a.check:
        rows=list(load(a.destination))
    else:
        root=Path(os.environ['RUN'])
        rows=[capture(root,s) for s in selection(a.edited,a.turbo)]
    print('validated',audit(rows,a.edited,a.turbo))
    if not a.check:
        a.destination.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
