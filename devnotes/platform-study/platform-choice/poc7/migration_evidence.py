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
