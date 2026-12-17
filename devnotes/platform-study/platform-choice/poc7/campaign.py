"""Matched fresh-process portfolio trials. Planning, validation and timing are separate."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import platform
import subprocess
import time

import incumbent
import loops
import manifest
import nativebench
import performance
import prepared
import recursive
import trial

from incumbent import controls


def capacity():
    cpu=Path('/sys/fs/cgroup/cpu.max')
    quota,period=cpu.read_text().split() if cpu.exists() else ('max','1')
    affinity=sorted(os.sched_getaffinity(0))
    return dict(affinity=affinity,quota=quota,period=period,
                available=min(len(affinity),len(affinity) if quota=='max' else int(quota)//int(period)))


def ordered(rows,confirm):
    for block in performance.schedule(confirm):
        for w in block['workers']:
            for case in manifest.cases:
                for mode in manifest.modes:
                    for route in block['routes']:
                        for spec in rows:
                            if (spec['workers'],spec['case'],spec['mode'],spec['route'])==(w,case,mode,route):
                                yield dict(spec,block=block['block'],order=block['order'][route])


def dispatch(root,row,side,prepare=False):
    route,case,mode,w=(row[k] for k in ('route','case','mode','workers'))
    n=None if prepare else row['policies']
    if prepare:
        w=1
    if route=='P':
        if mode=='cpu':
            return loops.run(root,case,side,w,n)
        if prepare:
            incumbent.execute(root,case,side,'build',1)
        return incumbent.execute(root,case,side,'verify' if prepare else 'timing',w)
    if side=='F':
        fn=nativebench.csharp if route=='C' else nativebench.julia
        return fn(root,case,mode,w,n)
    lang=row['control']
    if mode=='recursive':
        if prepare:
            recursive.build(root,lang,case)
        return recursive.run(root,lang,case,w,n)
    return prepared.run(root,lang,case,w,n)


def key(row):
    return tuple(row[k] for k in ('route','case','mode','workers','block'))


def validate_history(path,confirm):
    if not path.exists():
        return {}
    allowed={key(p):p for p in ordered(manifest.timing,confirm)}
    history={}
    for line in path.read_text().splitlines():
        p=json.loads(line)
        k=key(p)
        if k not in allowed or k in history or any(p[name]!=v for name,v in allowed[k].items()):
            raise ValueError(f'bad prior pair {k}')
        for side in 'HF':
            performance.passes(p[side])
        history[k]=p
    return history


def gate(root,spec):
    for mode in manifest.modes:
        row=trial.inspect(root,spec['route'],spec['case'],mode)
        if row['status']!='pass':
            raise ValueError(f"unverified {spec['route']} {spec['case']} {mode}")


def timed_side(root,spec,side):
    """Reuse the original control tree even when the candidate lives in a separate build."""
    if root.name not in ('wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
        return dispatch(root,spec,side)
    if os.environ.get('POC7_WIDE')!='1':
        raise ValueError('use replay.sh wide bench for the wide converter')
    import wide_screen
    if side=='H':
        return dispatch(root.parent,spec,side)
    import migration
    migration.verify_mode(root,spec)
    migration.verify_backend(root,spec)
    proof=wide_screen.shipped(root,spec)
    wide_screen.check_width(spec,proof)
    result=dispatch(root,spec,side)
    if result['artifact']!=proof['artifact']:
        raise ValueError('unverified wide artifact')
    if spec['route']=='C' and spec['mode']=='cpu':
        counters=result['worker']['handover']
        if (len(counters)!=spec['workers'] or any(p['fallbacks'] for p in counters)
                or sum(p['runs'] for p in counters)!=4*spec['policies']):
            raise ValueError('incomplete native schedule')
    return result


def run(root,rows,phase,resume,one=False):
    if not rows:
        raise ValueError('empty selection')
    confirm=phase=='confirm'
    host=capacity()
    head=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
    orders=root/'blocks.json'
    orders.write_text(json.dumps(dict(screen=performance.schedule(False),
                                      confirm=performance.schedule(True)),indent=2))
    if phase=='plan':
        print(json.dumps(dict(host,selected=len(rows),unavailable=sum(r['workers']>host['available'] for r in rows))))
        return 2
    if phase=='prepare':
        if root.name in ('wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
            raise ValueError('prepare controls in the parent and use wide compare prepare for candidates')
        if any(s['route']=='C' for s in rows):
            nativebench.stage_cs(root)
        seen=set()
        for row in rows:
            k=(row['route'],row['case'],row['mode'])
            if k in seen:
                continue
            seen.add(k)
            gate(root,row)
            for side in 'HF':
                dispatch(root,row,side,True)
                print('validated',k,side,flush=True)
        return 0
    if subprocess.check_output(['git','status','--porcelain','--',':(top)devnotes/platform-study']):
        raise ValueError('timing requires a clean checkout')
    path=root/('confirmation.jsonl' if confirm else 'screen-pairs.jsonl')
    history=validate_history(path,confirm)
    if history and not resume:
        raise ValueError('existing campaign requires --resume or new scratch')
    model=next((s for s in Path('/proc/cpuinfo').read_text().splitlines() if s.startswith('model name')),'')
    identity=dict(host,commit=head,cpu=model,kernel=platform.release(),host=platform.node())
    if any(row['identity']!=identity for row in history.values()):
        raise ValueError('campaign environment changed')
    if confirm:
        screen=validate_history(root/'screen-pairs.jsonl',False)
        freeze=json.loads((root/'finalists.json').read_text())
        if freeze['commit']!=head or freeze['screen']!=controls.digest(root/'screen-pairs.jsonl'):
            raise ValueError('stale finalist selection')
        for p in ordered(rows,False):
            if key(p) not in screen:
                raise ValueError('missing development block')
    blocked=False
    validated=set()
    for spec in ordered(rows,confirm):
        if spec['workers']>host['available']:
            blocked=True
            continue
        if key(spec) in history:
            continue
        k=key(spec)[:3]
        if k not in validated:
            gate(root,spec)
            validated.add(k)
        pair=dict(spec,identity=identity,bias_review='pending',phase=phase)
        for side in spec['order']:
            attempt=dict(spec,phase=phase,side=side,start=time.time(),load=os.getloadavg(),identity=identity)
            try:
                result=timed_side(root,spec,side)
                performance.passes(result)
                if confirm and result['artifact']!=freeze['artifacts']['/'.join(k)][side]:
                    raise ValueError('unselected worker')
                attempt.update(result=result)
                pair[side]=result
            except Exception as error:
                attempt.update(error=str(error))
                raise
            finally:
                controls.append(root/'timing-attempts.jsonl',dict(attempt,end=time.time()))
        controls.append(path,pair)
        history[key(spec)]=pair
        print(phase,key(spec),min(pair['H']['runs_s'])/min(pair['F']['runs_s']),flush=True)
        if one:
            return 0
    return 2 if blocked else 0


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('phase',choices=('plan','prepare','screen','confirm'),nargs='?',default='plan')
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--one',action='store_true',help='stop after one new matched pair')
    filters=('route','product','case','mode','workers')
    for field in filters:
        parser.add_argument('--'+field,action='append',type=int if field=='workers' else str,
                            choices=sorted({spec[field] for spec in manifest.timing}))
    args=parser.parse_args()
    rows=[r for r in manifest.timing if all(not getattr(args,k) or r[k] in getattr(args,k) for k in filters)]
    root=Path(os.environ['RUN'])
    with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        raise SystemExit(run(root,rows,args.phase,args.resume,args.one))
