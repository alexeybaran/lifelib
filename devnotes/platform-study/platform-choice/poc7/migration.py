"""Bounded development comparisons of native conversions with the original H."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import time

import campaign as c
from incumbent import controls


def verify_mode(root,row):
    route,case,mode=(row[k] for k in ('route','case','mode'))
    reports=[c.trial.inspect(root,route,case,m) for m in c.manifest.modes]
    src={'C':'Source.cs','J':'revision.jl','P':'effective.json'}[route]
    if any(x['status']!='pass' for x in reports) or len({x['artifacts'][src] for x in reports})!=1:
        raise ValueError(f'unverified or divergent editable source {route} {case}')
    return reports[0]['artifacts'][src]


def verify_backend(root,row):
    route,case,mode=(row[k] for k in ('route','case','mode'))
    work=root/'portfolio'/case/route/mode
    if route=='P':
        if root.name not in ('wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
            raise ValueError('use wide compare for compiled Python')
        return []
    if route=='C':
        proofs=root/'portfolio/cs-engine/cs/handover.json'
        files=list((work/'artifacts'/mode).glob('*/Generated.cs'))
        generated,=files
        marker='HandoverRuns' if mode=='cpu' else 'Pilot.Runtime.Memo'
        if marker not in generated.read_text():
            raise ValueError('missing native lowering '+marker)
    else:
        folder=work/'tree/native-performance-recovery/jl'
        proofs=folder/'handover.json'
        if 'const POC7_HANDOVER = true' not in (folder/'main.jl').read_text() or 'module Cells' not in (folder/'NativeCells.jl').read_text():
            raise ValueError('unstaged PilotCore runtime')
        reports=list((work/'runs').glob('*/artifacts/report.jl'))
        if not reports:
            raise ValueError('missing benchmark emission')
        if root.name in ('compact-handover','inline-handover','memo-handover','wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover') and case.startswith('myga-'):
            if mode=='recursive' and root.name=='memo-handover' and 'cells.INLINE_LIMIT[] = 0' not in (folder/'main.jl').read_text():
                raise ValueError('missing full memo staging')
            marker='SCHEDULE_COMPACT = true' if mode=='cpu' else 'RECURSIVE_BACKEND = :PilotCoreSpace'
            if not all(marker in p.read_text() for p in reports):
                raise ValueError('missing native lowering '+marker)
        if root.name in ('wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
            if 'const POC7_WIDE = true' not in (folder/'main.jl').read_text():
                raise ValueError('wide stage missing')
            if mode=='cpu' and not all('SCHEDULE_WIDE = true' in p.read_text() for p in reports):
                raise ValueError('missing wide schedule')
        if mode=='cpu' and not all('SCHEDULE_STORAGE' in p.read_text() for p in reports):
            raise ValueError('missing scheduled storage proof')
    import handover,hashlib
    specs=handover.CS.values() if route=='C' else [handover.JL]
    records=json.loads(proofs.read_text())
    for record,spec in zip(records,specs,strict=True):
        if record!=dict(revision=spec[1],path=spec[2],sha256=hashlib.sha256(handover.source(*spec)).hexdigest()):
            raise ValueError('changed handover dependency')
    return records


def run(root,rows,prepare,blocks,start=0):
    if os.environ.get('POC7_HANDOVER')!='1' or root.name not in ('native-handover','compact-handover','inline-handover','memo-handover','wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
        raise ValueError('use replay.sh native compare with a separate native workspace')
    if prepare and any(r['route']=='C' for r in rows):
        c.nativebench.stage_cs(root)
    journal=root/('migration-'+str(time.time_ns())+'.jsonl')
    print(journal,flush=True)
    for row in rows:
        route,case,mode=(row[k] for k in ('route','case','mode'))
        src=verify_mode(root,row)
        if prepare:
            result=c.dispatch(root,row,'F',True)
            deps=verify_backend(root,row)
            controls.append(journal,dict(row,phase='shipped',source=src,dependencies=deps,result=result))
            print('checked',route,case,mode,result['checked']['values'],flush=True)
            continue
        if row['workers']>c.capacity()['available']:
            raise ValueError('insufficient CPU capacity')
        deps=verify_backend(root,row)
        for block in range(start,start+blocks):
            pair=dict(row,source=src,dependencies=deps,block=block,order=('HF','FH')[block%2],
                      qualified=False,phase='diagnostic',variant=root.name)
            if root.name in ('wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
                import wide_screen,platform,subprocess
                proof=wide_screen.shipped(root,row)
                wide_screen.check_width(row,proof)
                pair.update(validation=proof,capacity=c.capacity(),host=platform.node(),
                            commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip())
            try:
                for side in pair['order']:
                    # The pinned control and its checked receipt stay in the original tree.
                    result=c.dispatch(root if side=='F' else root.parent,row,side)
                    pair[side]=result
                    c.performance.passes(result)
                    if side=='F' and route=='J' and root.name in ('wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
                        pair['recoveries']=result['worker']['recoveries']
                    if side=='F' and route=='C' and mode=='cpu':
                        stats=result['worker']['handover']
                        if not all(stats) or sum(s['runs'] for s in stats)!=4*row['policies'] or any(s['fallbacks'] for s in stats):
                            raise ValueError('native schedule fell back during timing')
                pair['ratio']=min(pair['H']['runs_s'])/min(pair['F']['runs_s'])
                if 'validation' in pair:
                    wide_screen.verify(pair)
                print('diagnostic',route,case,mode,row['workers'],block,pair['ratio'],flush=True)
            except Exception as exc:
                pair['error']=str(exc)
                raise
            finally:
                controls.append(journal,pair)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['prepare','measure'])
    parser.add_argument('--route',choices='PCJ',required=True)
    parser.add_argument('--mode',choices=c.manifest.modes)
    parser.add_argument('--case',choices=sorted({x['case'] for x in c.manifest.timing}),action='append',required=True)
    parser.add_argument('--workers',type=int,choices=[1,4],default=1)
    parser.add_argument('--blocks',type=int,choices=[1,2,6],default=2)
    parser.add_argument('--start-block',type=int,choices=range(6),default=0)
    a=parser.parse_args()
    if a.start_block+a.blocks>6:
        parser.error('at most six diagnostic blocks')
    rows=[r for r in c.manifest.timing if r['workers']==a.workers and r['route']==a.route
          and r['case'] in a.case and (a.mode is None or r['mode']==a.mode)]
    with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        run(Path(os.environ['RUN']),rows,a.action=='prepare',a.blocks,a.start_block)
