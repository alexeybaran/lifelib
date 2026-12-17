"""Checked C# mechanism experiments. No diagnostic enters the qualification grid."""
import argparse
import csv
import fcntl
import json
import os
from pathlib import Path
import random
import re
import shutil
import statistics
import tempfile
from contextlib import contextmanager

import numpy as np

import campaign
from cs_gap_emit import modify, VARIANTS
import manifest
import nativebench
import performance
import prepared
from incumbent import controls

ROWS=[s for s in manifest.timing if s['route']=='C' and s['mode']=='cpu']
SEED=performance.RULES['seed']
COUNTER_RUNS=('counters','jit')


def settings(variant,folder):
    result=dict(DOTNET_gcServer='1',DOTNET_TieredCompilation='1',DOTNET_TieredPGO='1',
                DOTNET_TC_QuickJitForLoops='0',CS_GAP_VARIANT=variant)
    if variant=='stable':
        result.update(DOTNET_TieredCompilation='0',DOTNET_TieredPGO='0')
    if variant=='jit':
        result.update(DOTNET_JitDisasm='NativeStudy.Models.Projection:* NativeStudy.Timing:* NativeStudy.PolicyProjection:*',
                      DOTNET_JitStdOutFile=str(folder/'jit.txt'))
    return result


@contextmanager
def child(settings):
    # Keep SDK location and CLI cache, explicitly opt in to each experiment.
    previous=dict(os.environ)
    for k in previous:
        if k.startswith(('DOTNET_','CS_','POC5_','COMPlus_','PILOT_')) and k not in (
                'DOTNET_ROOT','DOTNET_CLI_HOME','DOTNET_NOLOGO','DOTNET_CLI_TELEMETRY_OPTOUT'):
            del os.environ[k]
    os.environ.update(settings)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(previous)


def build(root,folder,variant,cases):
    folder.mkdir()
    for name in ('screen','books','gold'):
        (folder/name).symlink_to(root/name,target_is_directory=True)
    (folder/'dotnet-home').mkdir()
    src=folder/'input/cs'
    shutil.copytree(nativebench.P5/'cs',src)
    modify(src,variant)
    original=nativebench.P5
    with child({}):
        try:
            nativebench.P5=src.parent
            nativebench.stage_cs(folder)
        finally:
            nativebench.P5=original
        for case in cases:
            result=nativebench.csharp(folder,case,'cpu',1)
            worker=result['worker']
            target=folder/'portfolio'/case/'C/cpu'
            where,=(target/'artifacts/cpu').iterdir()
            proof={k:controls.digest(where/k) for k in
                   ('Source.cs','Formulas.cs','Generated.cs','plan.json','Policy.dll','contract.json')}
            if (worker['image'].lower()!=proof['Policy.dll'] or worker['plan'].lower()!=proof['plan.json']
                    or worker['values'].lower()!=result['checked']['output_sha256']
                    or result['checked']['strict_errors']):
                raise ValueError(f'{case} {variant} invalid shipped report')
            checks=dict(case=case,variant=variant,proof=proof,receipt=result,
                        sites=(where/'Generated.cs').read_text().count('private NativeStudy.GapPower gapSlot'))
            if variant!='standard':
                base=folder.parent/'standard/portfolio'/case/'C/cpu/proof.json'
                reference=json.loads(base.read_text())
                for k in ('Source.cs','plan.json','contract.json','Formulas.cs'):
                    if proof[k]!=reference['proof'][k]:
                        raise ValueError(f'{case} {variant} changed {k}')
                if reference['receipt']['checked']!=result['checked']:
                    raise ValueError(f'{case} {variant} changed shipped output')
            (target/'proof.json').write_text(json.dumps(checks,sort_keys=True))
            controls.append(folder.parent/'builds.jsonl',checks)


def verify_hashes(manifest,directory):
    paths=set()
    for line in manifest.read_text().splitlines():
        digest,name=line.split('  ',1)
        if name in paths or controls.digest(directory/name)!=digest:
            raise ValueError(f'changed staged dependency {name}')
        paths.add(name)
    if not paths:
        raise ValueError('empty build manifest')
    return paths


def reuse(root,prepared_dir,folder,variant,cases):
    """Reuse a driver only if its source hashes, host files and loaded images agree."""
    source=prepared_dir/variant
    folder.mkdir()
    for name in ('screen','books','gold'):
        (folder/name).symlink_to(root/name,target_is_directory=True)
    (folder/'dotnet-home').mkdir()
    engine=Path('portfolio/cs-engine')
    host=engine/'cs/driver'
    # Reconstruct the requested variant from current sources. The second
    # transformation is applied in nativebench.stage_cs before compilation.
    desired=folder/'input/cs'
    shutil.copytree(nativebench.P5/'cs',desired)
    modify(desired,variant)
    change_path=desired/'Timing.cs'
    nativebench.change(change_path,'var seconds=Enumerable.Range(0, mode=="recursive"?3:1).Select(_=>Pass()).ToArray();',
                       """var reference=(double[])sums[0].Clone();
        var seconds=new double[3];
        for (int pass=0;pass<3;pass++)
        {
            seconds[pass]=Pass();
            if (!sums[0].AsSpan().SequenceEqual(reference))
                throw new InvalidDataException("unstable pass");
        }""")
    (folder/'native-study').symlink_to(nativebench.STUDY/'native-study',target_is_directory=True)
    shutil.copytree(source/host,folder/host)
    driver=folder/host
    names=verify_hashes(driver/'source.sha256',desired)
    if not {'./'+p.name for p in desired.glob('*.cs')}<=names:
        raise ValueError('missing compiled source')
    binaries=verify_hashes(driver/'host.sha256',driver)
    if binaries!={'bin/'+p.name for p in (driver/'bin').iterdir()}:
        raise ValueError('incomplete host identity')
    summaries=[json.loads(line) for line in (prepared_dir/'builds.jsonl').read_text().splitlines()]
    for case in cases:
        target=Path('portfolio')/case/'C/cpu'
        proof,=[r for r in summaries if (r['case'],r['variant'])==(case,variant)]
        if json.loads((source/target/'proof.json').read_text())!=proof:
            raise ValueError('changed original build evidence')
        receipt=proof['receipt']
        if (receipt['engine']!=controls.digest(driver/'bin/Trial.dll')
                or receipt['source']!=controls.digest(root/'screen/C'/case/'cpu/artifacts/Source.cs')
                or receipt['checked']['strict_errors']):
            raise ValueError('stale benchmark driver or model')
        original,=(source/target/'artifacts/cpu').iterdir()
        if any(controls.digest(original/k)!=v for k,v in proof['proof'].items()):
            raise ValueError('changed prepared policy')
        # Reopen the current book and revalidate every shipped output against
        # the current oracle. Require identical deterministic code generation.
        with child({}):
            result=nativebench.csharp(folder,case,'cpu',1)
        actual,=(folder/target/'artifacts/cpu').iterdir()
        if (result['checked']!=receipt['checked'] or result['artifact']!=receipt['artifact']
                or result['worker']['image'].lower()!=receipt['artifact']
                or any(controls.digest(actual/k)!=v for k,v in proof['proof'].items())):
            raise ValueError('current build differs from prepared worker')
        record=dict(proof,receipt=result,reused_driver=str(prepared_dir))
        (folder/target/'proof.json').write_text(json.dumps(record,sort_keys=True))
        controls.append(folder.parent/'builds.jsonl',record)


def inspect_jit(folder,result):
    path=folder/'jit.txt'
    methods=path.read_text().split('; Assembly listing for method ')[1:]
    run=[m for m in methods if m.startswith('NativeStudy.Models.Projection:Run(')]
    if not run:
        raise ValueError('missing Run disassembly')
    output=Path(result['stamp']['command'][-1])
    il=Path(str(output)+'.il.json')
    if not any(m['Name']=='Run' and m['bytes'] for m in json.loads(il.read_text())):
        raise ValueError('missing Run IL')
    return dict(jit=controls.digest(path),il=controls.digest(il),methods=len(methods),
                run=[dict(version=m.splitlines()[0],size=int(re.search(r'Total bytes of code (\d+)',m)[1]),
                          calls=len(re.findall(r'^\s+call\s',m,re.M)),range_checks=m.count('CORINFO_HELP_RNGCHKFAIL'))
                     for m in run])


def control_jit(root,out,spec):
    """Reuse the prepared control, with its receipt and outputs confined to the diagnostic."""
    case=spec['case']
    destination=out/'control'
    if not destination.exists():
        destination.mkdir()
        (destination/'gold').symlink_to(root/'gold',target_is_directory=True)
    name=Path('portfolio')/case/'dotnet/cpu'
    if not (destination/name).exists():
        shutil.copytree(root/name,destination/name,ignore=shutil.ignore_patterns('runs','build.log'))
    capture=destination/case/str(spec['workers'])
    capture.mkdir(parents=True)
    config=settings('jit',capture)
    config['DOTNET_JitDisasm']='Backend.M:* Backend.LoopMain:* Backend.R:*'
    with child(config):
        report=prepared.run(destination,'dotnet',case,spec['workers'],spec['policies'])
    performance.passes(report)
    path=capture/'jit.txt'
    methods=path.read_text().split('; Assembly listing for method ')[1:]
    if not any(m.startswith('Backend.LoopMain:') for m in methods):
        raise ValueError('missing prepared disassembly')
    controls.append(out/'control-jit.jsonl',dict(spec,qualified=False,result=report,
                    requested=config,jit=controls.digest(path),methods=len(methods)))


def measure(out,spec,variant,block):
    folder=out/variant
    case,w,n=spec['case'],spec['workers'],spec['policies']
    capture=folder/case/str(w)/str(block)
    capture.mkdir(parents=True)
    config=settings(variant,capture)
    with child(config):
        result=nativebench.csharp(folder,case,'cpu',w,n)
    times=performance.passes(result)
    worker=result['worker']
    if (any(worker['settings'].get(k)!=v for k,v in config.items())
            or worker['short_reduction']!=(variant=='short')):
        raise ValueError('child settings mismatch')
    proof=json.loads((folder/'portfolio'/case/'C/cpu/proof.json').read_text())
    if (worker['plan'].lower()!=proof['proof']['plan.json'] or
            result['artifact']!=proof['proof']['Policy.dll']):
        raise ValueError('changed loaded image or plan')
    row=dict(spec,variant=variant,block=block,result=result,qualified=False,
             us_policy=float(np.median(times))*1e6/n,
             ns_entry=float(np.median(times))*1e9/(n*worker['full']))
    if variant=='jit':
        row['jit']=inspect_jit(capture,result)
    if variant=='counters':
        counts=worker['counters']
        if counts['passes']!=4 or sum(counts['active'])%4 or not sum(counts['steps']):
            raise ValueError('invalid instrumentation')
        row['months']=sum(counts['active'])//4
        row['worker_us_per_month']=sum(counts['projectionTicks'])*1e6/counts['frequency']/sum(counts['active'])
    return row


def experiment(root,cases,workers,choices,blocks,prepared_dir=None):
    if max(workers)>campaign.capacity()['available']:
        raise ValueError('insufficient CPU capacity')
    if blocks<0 or blocks%2:
        raise ValueError('need an even number of diagnostic blocks')
    out=Path(tempfile.mkdtemp(prefix='cs-gap-',dir=root))
    print(out,flush=True)
    choices=list(dict.fromkeys(['standard',*choices]))
    rng=random.Random(SEED)
    for variant in choices:
        if prepared_dir is None:
            build(root,out/variant,variant,cases)
        else:
            reuse(root,prepared_dir.resolve(),out/variant,variant,cases)
    if not blocks:
        return out
    for spec in sorted(ROWS,key=lambda s:s['workers']):
        if spec['case'] not in cases or spec['workers'] not in workers:
            continue
        reference=None
        for block in range(blocks):
            if not block%2:
                order=[v for v in choices if v not in COUNTER_RUNS]
                rng.shuffle(order)
            else:
                order.reverse()
            for variant in order+([v for v in choices if v in COUNTER_RUNS] if block==blocks-1 else []):
                try:
                    row=measure(out,spec,variant,block)
                    actual=row['result']['verified_output']
                    if reference is None:
                        reference=actual
                    if actual!=reference:
                        raise ValueError('aggregate bytes differ across variants')
                except Exception as exc:
                    controls.append(out/'errors.jsonl',dict(spec,block=block,variant=variant,error=str(exc)))
                    raise
                controls.append(out/'runs.jsonl',row)
                print(spec['case'],spec['workers'],block,variant,row['us_policy'],flush=True)
        if 'jit' in choices:
            control_jit(root,out,spec)
    compare(out,blocks)
    return out


def compare(out,blocks):
    rows={}
    for line in (out/'runs.jsonl').read_text().splitlines():
        row=json.loads(line)
        if row['variant'] in COUNTER_RUNS:
            continue
        key=row['case'],row['workers'],row['variant']
        series=rows.setdefault(key,{})
        if row['block'] in series:
            raise ValueError('duplicate diagnostic')
        series[row['block']]=float(np.median(performance.passes(row['result'])))*1e6/row['policies']
    expected=set(range(blocks))
    with (out/'diagnostic.csv').open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['case','workers','variant','blocks','baseline_us_policy','variant_us_policy','paired_us_saved'])
        for (case,w,v),trial in rows.items():
            baseline=rows[case,w,'standard']
            if baseline.keys()!=expected or trial.keys()!=expected:
                raise ValueError('missing diagnostic block')
            median=statistics.median
            writer.writerow([case,w,v,blocks,median(baseline.values()),median(trial.values()),
                             median(baseline[i]-trial[i] for i in expected)])


def peers(history,spec,blocks):
    """Use matched complete blocks. Recompute the fastest route within each bootstrap draw."""
    case,w,n=spec['case'],spec['workers'],spec['policies']
    common=[i for i in range(blocks) if all((r,case,'cpu',w,i) in history for r in 'PCJ')]
    result=dict(case=case,workers=w,common_blocks=len(common),status='incomplete')
    if not common:
        return result
    series=[]
    for route in 'PCJ':
        records=[history[route,case,'cpu',w,i] for i in common]
        for side in 'HF':
            if len({r[side]['artifact'] for r in records})!=1:
                raise ValueError('changed benchmark image')
        series.append([np.median(performance.passes(r['F']))*1e6/n for r in records])
        if route=='C':
            result['control_us']=np.median([np.median(performance.passes(r['H']))*1e6/n for r in records])
            result['own_ratio']=np.median([min(performance.passes(r['H']))/min(performance.passes(r['F'])) for r in records])
    data=np.asarray(series)
    medians=np.median(data,axis=1)
    result.update(P_us=medians[0],C_us=medians[1],J_us=medians[2],
                  share=medians.min()/medians[1],residual_us=medians[1]-medians.min())
    if len(common)!=blocks:
        return result  # Report observations only. Never bootstrap an incomplete design.
    rng=np.random.default_rng(SEED)
    sampled=rng.integers(blocks,size=(performance.RULES['bootstrap'],blocks))
    draws=np.median(data[:,sampled],axis=2)
    lo,hi=np.percentile(draws.min(axis=0)/draws[1],[2.5,97.5])
    result.update(status='diagnostic',lower=lo,upper=hi,near_parity_lower=lo>=.95)
    return result


def peer_table(root,confirm,receipts=None):
    path=(receipts or root)/('confirmation.jsonl' if confirm else 'screen-pairs.jsonl')
    history=campaign.validate_history(path,confirm)
    rows=[peers(history,s,performance.RULES['pairs' if confirm else 'screen']) for s in ROWS]
    out=root/('cs-gap-confirm.csv' if confirm else 'cs-gap-screen.csv')
    with out.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(out)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['experiment','screen','confirm'])
    parser.add_argument('--case',choices=sorted({s['case'] for s in ROWS}),action='append')
    parser.add_argument('--workers',choices=[1,4,8],type=int,action='append')
    parser.add_argument('--variant',choices=VARIANTS,action='append')
    parser.add_argument('--blocks',type=int,default=6)
    parser.add_argument('--prepared',type=Path)
    parser.add_argument('--receipts',type=Path)
    args=parser.parse_args()
    root=Path(os.environ['RUN']).resolve()
    with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action=='experiment':
            cases=list(dict.fromkeys(args.case or [])) or ['myga-base','base-2','ulsg-base']
            workers=list(dict.fromkeys(args.workers or [])) or [1,4]
            if any(not any((s['case'],s['workers'])==(case,w) for s in ROWS) for case in cases for w in workers):
                raise ValueError('unregistered workload')
            experiment(root,cases,workers,args.variant or VARIANTS,args.blocks,args.prepared)
        else:
            peer_table(root,args.action=='confirm',args.receipts)
