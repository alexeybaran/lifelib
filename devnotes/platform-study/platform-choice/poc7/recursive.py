"""Instrument the original .NET and Julia toolkit controls in private trees."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
from incumbent import controls, change, extract, STUDY
import manifest


def amend(tree,lang,case):
    project=tree/'pilot'/lang
    if lang=='dotnet':
        driver=project/'src/Pilot/UnseenTask.cs'
        for old,new in [
            ('var partials = new List<double[][]>();','var partials = new double[threads][][];'),
            ('void Worker()', 'void Worker(int slot)'),
            ('lock (partials) partials.Add(part);','partials[slot] = part;'),
            ('int i = Interlocked.Increment(ref next);','int i = cursor++;'),
            ('if (i >= N) break;', 'if (i >= N*(slot+1)/threads) break;'),
            ('partials[slot] = part;', 'partials[slot] = part; int cursor=N*slot/threads;'),
            ('Select(_ => new Thread(() => { try { Worker();','Select(slot => new Thread(() => { try { Worker(slot);'),
            ('double warm = double.PositiveInfinity;', '''var times = new List<double>();
        var reference = r;
        double warm = double.PositiveInfinity;'''),
            ('warm = Math.Min(warm, sw.Elapsed.TotalSeconds - a);','''times.Add(sw.Elapsed.TotalSeconds - a);
            warm = Math.Min(warm, times[^1]);
            for (int j=0; j<r.Length; j++)
                if (!r[j].AsSpan().SequenceEqual(reference[j])) throw new Exception("inconsistent warm output");'''),
            ('Directory.CreateDirectory(outDir);','''Directory.CreateDirectory(outDir);
        File.WriteAllText(Path.Combine(outDir,"passes.json"), System.Text.Json.JsonSerializer.Serialize(times));''')]:
            change(driver,old,new)
    else:
        driver=project/'src/proj_driver.jl'
        change(driver,'    warm = Inf','    times = Float64[]\n    warm = Inf')
        change(driver,'        warm = min(warm, time() - t0)','''        push!(times,time()-t0)
        warm = min(warm, times[end])
        r2 == res || error("inconsistent warm output")''')
        change(driver,'    mkpath(out)','    mkpath(out)\n    write(joinpath(out,"passes.json"),JSON.json(times))')
    if case not in ('myga-transfer','S-fee'):
        return
    key=controls.PRODUCTS[manifest.product(case)][1]
    file=(project/f'src/Models/{key.title()}/{key.title()}Tuned.g.cs' if lang=='dotnet'
          else project/f'model/{key}.jl')
    if key=='myga':
        anchor='return acquisition + maintenance * pols_if(t)'
        edit='0.1875 * pols_if(t)'
    else:
        anchor=' + expense_claim * pols_death(t)'
        edit='(grace_mth(t) > 0 ? pols_if(t) / 8.0 : 0.0)'
    (tree/(lang+'.diff')).write_text(change(file,anchor,anchor+' + '+edit))


def build(root,lang,case):
    base=root/'portfolio'/case/lang/'recursive'
    if base.exists():
        base.rename(base.with_name('recursive-'+str(time.time_ns())))
    variant='amount2' if case=='amount2-2' else 'base'
    tree=controls.toolkit(base,variant)
    amend(tree,lang,case)
    # P5 also applies the 22-field VA change to this private copy.
    if lang=='dotnet':
        controls.build_recursive(base,'cs',variant)
    else:
        task=controls.PRODUCTS[manifest.product(case)][1]
        book=controls.edited_recursive_book(base,tree) if variant=='amount2' else STUDY/'round2'/(task+'-inputs')
        project=tree/'pilot/julia'
        inputs,unused=controls.julia_inputs(book,project/f'model/{task}.jl',base/'inputs')
        env=dict(os.environ,**{f'PILOT_{task.upper()}_INPUTS':str(inputs)})
        package={'myga':'PilotMYGA','va':'PilotVA','unseen':'PilotUnseen'}[task]
        controls.invoke(['julia','--startup-file=no','-O3',f'--project={project}','-e',
                         'using Pkg; Pkg.instantiate(;allow_autoprecomp=false); using '+package],
                        base/'compile',env=env)
        (base/'unused.json').write_text(json.dumps(unused))


def run(root,lang,case,workers,n=None):
    base=root/'portfolio'/case/lang/'recursive'
    variant='amount2' if case=='amount2-2' else 'base'
    tree=controls.toolkit(base,variant)
    model=manifest.product(case)
    key=controls.PRODUCTS[model][1]
    book=STUDY/'round2'/(key+'-inputs')
    if variant=='amount2':
        book=controls.edited_recursive_book(base,tree)
    label='shipped' if n is None else 'timing'+str(n)
    folder=base/'runs'/str(time.time_ns())
    output=folder/'out'
    output.mkdir(parents=True)
    env={k:v for k,v in os.environ.items() if not k.startswith('PILOT_')}
    project=tree/'pilot'/lang
    if lang=='dotnet':
        binary=project/'src/Pilot/bin/Release/net10.0/Pilot.dll'
        spec=folder/'spec.json'
        subprocess.run([sys.executable,project/'gen/make_spec.py',key,book/'results.json',spec],check=True)
        env.update(PILOT_VARIANT='tuned-pgo',DOTNET_gcServer='1',**{f'PILOT_{key.upper()}_SPEC':str(spec)})
        cmd=['dotnet',binary,key,book,output,label,str(workers)]
        files=[*sorted(binary.parent.glob('*.dll')),binary.with_suffix('.runtimeconfig.json'),spec]
    else:
        inputs,unused=controls.julia_inputs(book,project/f'model/{key}.jl',folder/'inputs')
        cmd=['julia','--startup-file=no',f'--threads={workers}','-O3',f'--project={project}',
             project/f'src/{key}_main.jl',inputs,output,label,str(workers)]
        if key=='unseen':
            cmd.append('tuned')
        files=[project/'Project.toml',project/'Manifest.toml',*sorted(project.rglob('*.jl'))]
    import hashlib
    hashes={str(f.relative_to(project)) if project in f.parents else f.name:controls.digest(f) for f in files}
    artifact=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    receipt=base/'validated.json'
    if n is not None and json.loads(receipt.read_text())['artifact']!=artifact:
        raise ValueError('control image drift')
    stamp=controls.invoke(cmd,folder,env=env)
    worker=json.loads((output/f'timing_{key}.json').read_text())
    times=json.loads((output/'passes.json').read_text())
    if worker['book']!=label or worker['threads']!=workers or abs(worker['warm_run_s']-min(times))>1e-8:
        raise ValueError('control dimensions or times')
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected=ref['values'][:,:20] if case=='base-2' else ref['values']
    checked=controls.verify_values(output/(key+('_totals.bin' if n else '_results.bin')),expected,n)
    digest=checked['output_sha256']
    result=dict(case=case,language=lang,runs_s=times,worker=worker,checked=checked,stamp=stamp,
                artifact=artifact,verified_artifact=artifact,outputs=[digest]*3,verified_output=digest,flags=0)
    if n is None:
        receipt.write_text(json.dumps(dict(result,files=hashes)))
    controls.append(root/'recursive.jsonl',result)
    return result


if __name__=='__main__':
    root=Path(os.environ['RUN'])
    lang=sys.argv[1]
    for case in sys.argv[2:]:
        build(root,lang,case)
        print(case,run(root,lang,case,1)['checked'],flush=True)
