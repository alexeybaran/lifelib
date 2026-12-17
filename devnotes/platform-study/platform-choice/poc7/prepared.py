"""Instrument the prepared .NET and Julia loop controls without exposing them to a candidate."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np
from incumbent import controls, change, STUDY
from loops import amend
import manifest


def instrument(source,lang):
    if lang=='dotnet':
        file=source/'src/Loop.cs'
        change(file,'''                while (true)
                {
                    long a = Interlocked.Add(ref next, task) - task;
                    if (a >= N) break;
                    long b = Math.Min(a + task, N);''','''                {
                    long a=N*ww/W;
                    long b=N*(ww+1)/W;''')
        change(file,'            var runs = new List<double>();','''            var runs = new List<double>();
            var reference = tot;
            var rows = res?.ToArray();
            var labels = disc.ToArray();
            if (errs[0]!=0 || errs[1]!=0) throw new Exception("warmup errors");''')
        change(file,'runs.Add(sw.Elapsed.TotalSeconds); }','''runs.Add(sw.Elapsed.TotalSeconds);
                if (errs[0]!=0 || errs[1]!=0 || !tot.AsSpan().SequenceEqual(reference)
                    || (res != null && !res.AsSpan().SequenceEqual(rows)) || !disc.AsSpan().SequenceEqual(labels))
                    throw new Exception("pass output changed");
            }''')
    else:
        file=source/'src/loop.jl'
        change(file,'''            while true
                local lo = Threads.atomic_add!(next, task)
                lo >= N && break
                policies!(M, ctx, w, lo, min(lo + task, N) - 1, pp, disc, ord)
            end''','''            policies!(M, ctx, w, div(N*(wi-1),W), div(N*wi,W)-1, pp, disc, ord)''')
        file=source/'src/cli.jl'
        anchor='    run() = Base.invokelatest(Loop.run_book, M, df, dd, di, N, W; shipped = shipped, ord = ord)'
        before=file.read_text().split(anchor)[1].split('    tot, pp, disc, w = r')[0]
        if before.count('push!(runs')!=1:
            raise ValueError('unexpected Julia runner')
        change(file,anchor+before,anchor+'''
    t = time_ns(); r = run(); warm = (time_ns() - t) / 1e9
    reference = r
    r[4].cnt == r[4].flags == 0 || error("warmup failure")
    runs = Float64[]
    for _ in 1:REPS
        t = time_ns(); r = run(); push!(runs, (time_ns() - t) / 1e9)
        r[4].cnt == r[4].flags == 0 && r[1:3] == reference[1:3] || error("changed pass")
    end
''')


def setup(root,lang,case,work):
    model=manifest.product(case)
    base,matched=controls.stage_loop(root)
    src=matched if case=='amount2-2' else base
    plan=json.loads((src/'schedule'/(model+'.json')).read_text())
    if case in ('myga-transfer','S-fee'):
        amend(plan,case)
    plan['inputs']['dir']=str(STUDY/'round2'/(controls.PRODUCTS[model][1]+'-inputs'))
    expected=json.loads((root/'gold'/(case+'.json')).read_text())['columns']
    if [q['name'] for q in plan['quantities']]!=(expected[:20] if case=='base-2' else expected):
        raise ValueError('control column mismatch')
    dest=work/'schedule'
    dest.mkdir(parents=True)
    (dest/(model+'.json')).write_text(json.dumps(plan))
    source=work/lang
    shutil.copytree(src/lang,source,ignore=shutil.ignore_patterns('build','bin','obj','results'))
    instrument(source,lang)
    if lang=='dotnet':
        controls.invoke(['bash',source/'run.sh','loop-build',model,'f64'],work/'build')


def run(root,lang,case,workers,n=None):
    model=manifest.product(case)
    key=controls.PRODUCTS[model][1]
    work=root/'portfolio'/case/lang/'cpu'
    if n is None:
        if work.exists():
            work.rename(work.with_name('cpu-'+str(time.time_ns())))
        setup(root,lang,case,work)
    source=work/lang
    folder=work/'runs'/str(time.time_ns())
    out=folder/'out'
    out.mkdir(parents=True)
    data=STUDY/'round2'/(key+'-inputs')
    book='shipped' if n is None else str(n)
    env=dict(os.environ,PILOT_CPU_SORT='0',PILOT_REPS='3',PILOT_DATA=str(data))
    files=[work/'schedule'/(model+'.json')]
    if lang=='dotnet':
        dll=source/f'build/{model}/loop-f64/bin/Release/net10.0/Backend.dll'
        cmd=['dotnet',dll,data,book,str(workers),out,model]
        files+=[dll,dll.with_suffix('.runtimeconfig.json')]
    else:
        cmd=['julia','--startup-file=no','-t',str(workers),'-O3',f'--project={source}',source/'src/cli.jl',
             'loop-run',model,book,str(workers),'f64',out]
        files+=[source/'Project.toml',source/'Manifest.toml',*sorted((source/'src').glob('*.jl'))]
    identity={str(p.relative_to(work)):controls.digest(p) for p in files}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    receipt=work/'validated.json'
    if n is not None and json.loads(receipt.read_text())['artifact']!=digest:
        raise ValueError('prepared control drift')
    stamp=controls.invoke(cmd,folder,env=env)
    worker=controls.last_json(folder/'stdout.log')
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected=ref['values'][:,:20] if case=='base-2' else ref['values']
        if n is None and not np.array_equal(ref['discrete'].ravel(),np.fromfile(out/'discrete_shipped.bin','<i8')):
            raise ValueError('decision mismatch')
    if (worker.get('ok') is False or worker['workers']!=workers or worker['policies']!=(n or len(expected))
            or worker['precision']!='f64' or worker['errors']['flags'] or worker['errors']['policies']):
        raise ValueError(worker)
    checked=controls.verify_values(Path(worker['out']),expected,n)
    result=dict(artifact=digest,verified_artifact=digest,case=case,language=lang,flags=0,
                runs_s=worker['runs_s'],outputs=[checked['output_sha256']]*3,verified_output=checked['output_sha256'],
                stamp=stamp,checked=checked,worker=worker)
    if n is None:
        receipt.write_text(json.dumps(dict(result,files=identity)))
    controls.append(root/'prepared.jsonl',result)
    return result


if __name__=='__main__':
    root=Path(os.environ['RUN'])
    for case in sys.argv[2:]:
        print(case,run(root,sys.argv[1],case,1)['checked'],flush=True)
