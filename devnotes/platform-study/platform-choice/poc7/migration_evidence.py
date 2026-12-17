"""Reinspect native full reports, source lineage and selected emitter features."""
import json
from pathlib import Path
import re
import sys
import trial

def receipt(root,route,case,mode):
    row=trial.inspect(root,route,case,mode)
    if row['status']!='pass':
        raise ValueError((route,case,mode,row.get('reason')))
    work=root/'screen'/route/case/mode
    a=work/'artifacts'
    if route=='J':
        text=(a/'report.jl').read_text()
        row['identity']=(a/'artifact.sha256').read_text().strip()
        stage=work/'tree/native-performance-recovery/jl'
        data=(stage/'NativeCells.jl').read_text()
        if 'module Cells' not in data or 'const POC7_HANDOVER = true' not in (stage/'main.jl').read_text():
            raise ValueError('native stage required')
        row['native_runtime']=trial.screen.verify.digest(stage/'NativeCells.jl')
        if mode=='cpu':
            items=re.findall(r'\(id = (\d+), inputs = (\d+), ring = ([01]), lag = (\d+)\)',text)
            if not items or len(items)!=row['audit']['scheduled_instances']:
                raise ValueError('unverified native storage map')
            row.update(steps=len(items),inputs=sum(int(x[1]) for x in items),
                       no_ring=sum(x[2]=='0' for x in items),max_local_age=max(int(x[3]) for x in items))
    else:
        text=(a/'Generated.cs').read_text()
        worker=next(json.loads(s) for s in (work/'stdout.log').read_text().splitlines()
                    if s.startswith('{') and json.loads(s).get('image','').lower()==row['artifacts']['Policy.dll']
                    and 'key' in json.loads(s))
        row['identity']=row['artifacts']['Policy.dll']
        if mode=='cpu':
            if 'HandoverRuns' not in text or not worker['handover']:
                raise ValueError('missing native schedule')
            row['dispatch']=worker['handover']
        else:
            row['memo_sites']=len(re.findall(r'private Pilot\.Runtime\.Memo(?:F2|F|L) ',text))
            if not row['memo_sites']:
                raise ValueError('missing typed memo')
    return row


def verify(rows):
    primary={(r['route'],r['case'],r['mode']):r for r in map(json.loads,
            (Path(__file__).parent/'evidence/runs.jsonl').read_text().splitlines())}
    seen=set()
    for r in rows:
        key=r['route'],r['case'],r['mode']
        if key in seen or r['status']!='pass':
            raise ValueError(key)
        seen.add(key)
        prior=primary[key]
        source='Source.cs' if r['route']=='C' else 'revision.jl'
        if r['artifacts'][source]!=prior['artifacts'][source]:
            raise ValueError(('changed model',key))
        for name in ('input','oracle','ids','discrete','flags','values'):
            if r[name]!=prior[name]:
                raise ValueError((key,name))
        for name in ('ids','discrete','flags'):
            if r['hashes'][name]!=prior['hashes'][name]:
                raise ValueError((key,name))
    return len(seen)


if __name__=='__main__':
    root=Path(sys.argv[1])
    targets=[x for x in trial.manifest.timing if x['workers']==1 and x['route'] in 'CJ']
    rows=[receipt(root,r['route'],r['case'],r['mode']) for r in targets]
    if verify(rows)!=24:
        raise ValueError('incomplete native portfolio')
    (root/'native-reports.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))


def audit_saved(directory):
    """Tie each diagnostic to the successful full and shipped reports for that build."""
    from performance import passes
    def read(name):
        return list(map(json.loads,(directory/(name+'.jsonl')).read_text().splitlines()))
    def key(r):
        return r['route'],r['case'],r['mode']
    full=read('native-reports')
    count=verify(full)
    primary={key(r):r for r in full}
    expected={key(r) for r in trial.manifest.timing if r['workers']==1 and r['route'] in 'CJ'}
    inline=directory.name=='inline'
    memo=directory.name=='memo'
    compact=directory.name in ('inline','compact','memo')
    if compact:
        expected={k for k in expected if k[0]=='C' or k[1]=='myga-transfer'}
    if inline:
        expected={k for k in expected if k[0]=='C' and k[1]=='myga-transfer'}
    if memo:
        expected={k for k in expected if k[0]=='J'}
    if primary.keys()!=expected:
        raise ValueError('native coverage')
    def dispatch(stats,n):
        if stats['runs']!=n or stats['fallbacks']:
            raise ValueError('schedule fallback')
    for k,r in primary.items():
        if k[0]=='J':
            if k[2]=='cpu' and (r['audit']['demand_cell_methods'] or r['steps']!=r['audit']['scheduled_instances']):
                raise ValueError('Julia demand path')
        elif k[2]=='cpu':
            dispatch(r['dispatch'],r['ids'])
        elif not r['memo_sites']:
            raise ValueError('missing memo sites')
    widths={}
    for r in read('width'):
        k=key(r)
        p=primary[k]
        if k in widths or r['checked']['strict_errors'] or len(r['artifact'])!=64:
            raise ValueError(('width',k))
        if k[0]=='C':
            if r['source']!=p['artifacts']['Source.cs'] or r['worker']['image'].lower()!=r['artifact']:
                raise ValueError(('C image',k))
            if k[2]=='cpu':
                dispatch(r['worker']['handover'],p['ids'])
        widths[k]=r
    if memo:
        expected={k for k in expected if k[2]=='recursive'}
    if inline:
        k=('C','myga-transfer','recursive')
        probe=read('probe')
        plan=directory/'probe-plan.json'
        if trial.screen.verify.digest(plan)!=probe[0]['plan'].lower():
            raise ValueError('inline probe plan')
        names=set(json.loads(plan.read_text())['inlineSafe'])
        if names!={'PointId','Root','Current','Integer','F2'}:
            raise ValueError('unsafe recursive fill')
        tests=[r for r in probe if 'test' in r]
        if len({r['test'] for r in tests})!=14 or not all(r['passed'] for r in tests):
            raise ValueError('cache regression')
        rejected=read('negative')
        for r in rejected:
            reason='cycle' if r['case']=='M-cycle' else 'negative history'
            if not r['exit'] or reason not in r['reason'].lower():
                raise ValueError('incorrect rejection')
        if len(rejected)!=4 or {(r['case'],r['mode']) for r in rejected if r['status']=='refused'}!={
                (case,mode) for case in ('M-cycle','V-invalid') for mode in ('cpu','recursive')}:
            raise ValueError('inline refusal')
        if not widths[k]['inlineSafe'] or widths[k]['inlineSafe']!=primary[k]['inlineSafe']:
            raise ValueError('missing inline proof')
    if widths.keys()!={k for k in expected if k[0]=='C' or k[1].startswith('myga-')}:
        raise ValueError('shipped coverage')
    if not compact:
        extra=read('c-recursive')
        targets={key(r) for r in map(json.loads,(directory.parent/'runs.jsonl').read_text().splitlines())
                 if r['route']=='C' and r['mode']=='recursive'}
        if len(extra)!=len(targets) or {key(r) for r in extra}!=targets or {r['case'] for r in extra if r['status']=='refused'}!={'M-cycle','V-invalid'}:
            raise ValueError('recursive grid')
        if verify([r for r in extra if r['status']=='pass'])!=59:
            raise ValueError('recursive reports')
    seen=set()
    for r in read('transfer'):
        k=key(r)
        if 'error' in r:
            if compact or 'Package JSON' not in r['error']:
                raise ValueError('unreviewed attempt')
            continue
        block=r['block']
        spec=next(s for s in trial.manifest.timing if key(s)==k and s['workers']==1)
        if any(r[name]!=value for name,value in spec.items()):
            raise ValueError('transfer workload')
        for side in 'HF':
            if r[side]['checked']['strict_errors'] or r[side]['checked']['values']!=7920:
                raise ValueError('transfer aggregate')
            if r[side]['stamp']['exit']!=0:
                raise ValueError('worker exit')
        jit=r['F']['stamp']['settings']['DOTNET_TC_QuickJitForLoops']=='0'
        if jit:
            for side in 'HF':
                settings=r[side]['stamp']['settings']
                if [settings[k] for k in ('DOTNET_TC_QuickJitForLoops','DOTNET_TieredPGO','DOTNET_gcServer')]!=['0','1','1']:
                    raise ValueError('unmatched release settings')
        if inline and not r['F']['worker']['active_vector']:
            raise ValueError('missing active reduction')
        if (k,block,jit) in seen or r['qualified'] or r['order']!=('HF','FH')[block%2]:
            raise ValueError('diagnostic order')
        seen.add((k,block,jit))
        source='Source.cs' if k[0]=='C' else 'revision.jl'
        if r['source']!=primary[k]['artifacts'][source] or r['F']['artifact']!=widths[k]['artifact']:
            raise ValueError(('timed artifact',k))
        if min(passes(r['H']))/min(passes(r['F']))!=r['ratio']:
            raise ValueError('ratio')
        if k[0]=='C' and k[2]=='cpu':
            if len(r['F']['worker']['handover'])!=1:
                raise ValueError('missing schedule counters')
            for stats in r['F']['worker']['handover']:
                dispatch(stats,4*r['policies'])
    required={(k,0,inline) for k in expected if k[1]=='myga-transfer'}
    if directory.name=='compact':
        required.update((k,1,False) for k,b,jit in list(required) if k[0]=='C' or k[2]=='cpu')
        required.update((('C','myga-transfer','cpu'),b,True) for b in (0,1))
    if inline:
        required.add((('C','myga-transfer','cpu'),1,True))
    if seen!=required:
        raise ValueError('transfer coverage')
    return count,len(widths),len(seen)
