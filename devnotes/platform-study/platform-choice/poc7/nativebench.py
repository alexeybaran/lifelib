"""Checked portfolio builds for native candidate workers."""
import fcntl
import json
import os
from pathlib import Path
import shutil
import sys
import time

import numpy as np

from incumbent import change, controls, STUDY
import manifest

P5=STUDY/'native-performance-recovery'


def stage_cs(root):
    # Stage monitoring in scratch to preserve earlier replay patches.
    base=root/'portfolio/cs-engine'
    if base.exists():
        base.rename(base.with_name('cs-engine-'+str(time.time_ns())))
    dest=base/'native-performance-recovery/cs'
    shutil.copytree(P5/'cs',dest)
    for name in ('native-study','verified','round2'):
        (base/name).symlink_to(STUDY/name)
    if os.environ.get('POC7_HANDOVER')=='1':
        from cs_gap_emit import VECTOR_REDUCTION
        change(dest/'Timing.cs','for(int i=0;i<length;i++) total[i]+=values[i];',VECTOR_REDUCTION)
    change(dest/'Timing.cs','var seconds=Enumerable.Range(0, mode=="recursive"?3:1).Select(_=>Pass()).ToArray();',
           '''var reference=(double[])sums[0].Clone();
        var seconds=new double[3];
        for (int pass=0;pass<3;pass++)
        {
            seconds[pass]=Pass();
            if (!sums[0].AsSpan().SequenceEqual(reference))
                throw new InvalidDataException("unstable pass");
        }''')
    env=dict(os.environ,POC7_STAGE=str(Path(__file__).with_name('handover.py')),HOME=str(root/'dotnet-home'),POC5_OUT=str(base),POC4_BOOKS=str(root/'books'))
    controls.invoke(['bash',dest/'replay.sh','build-driver'],base/'log',env=env)


def csharp(root,case,mode,workers,n=None):
    engine=root/'portfolio/cs-engine/cs/driver/bin/Trial.dll'
    checked=root/'screen/C'/case/mode
    work=root/'portfolio'/case/'C'/mode
    data=checked/'driver'
    name='ulsg-base' if case=='S-fee' else case.removesuffix('-2')
    report='benchmark22' if case=='amount2-2' else 'benchmark'
    variant=name+'-'+report
    label=name+'-2' if name in ('amount2','base') else name
    artifacts=work/'artifacts'/mode/variant
    folder=work/'runs'/str(time.time_ns())
    cmd=['dotnet',engine,data,work]
    env=dict(os.environ,CS_REPORT=report,CS_MODE=mode,DOTNET_gcServer='1')
    for key in ('CS_REUSE','CS_BOOK','CS_CACHE','CS_REDUCTION','CS_EDIT'):
        env.pop(key,None)
    if env.get('POC7_ACTIVE_VECTOR')=='1':
        env['CS_REDUCTION']='active-vector'
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected=ref['values'][:,:20] if case=='base-2' else ref['values']
        ids=ref['ids']
    receipt=work/'validated.json'
    image=artifacts/'Policy.dll'
    if n is None:
        stamp=controls.invoke(cmd+[name],folder,env=env)
        worker=controls.last_json(folder/'stdout.log')
        output=work/mode/(label+'-'+report)
        for key,ref in [('ids',ids),('flags',np.zeros_like(ids))]:
            if not np.array_equal(np.fromfile(output/(key+'.bin'),'<i8'),ref.ravel()):
                raise ValueError(key)
        source=controls.digest(artifacts/'Source.cs')
        if source!=controls.digest(checked/'artifacts/Source.cs'):
            raise ValueError('timing model differs from correctness build')
        result=dict(case=case,mode=mode,source=source,artifact=controls.digest(image),
                    engine=controls.digest(engine),stamp=stamp,worker=worker,
                    checked=controls.verify_values(output/'values.bin',expected))
        receipt.write_text(json.dumps(result))
    else:
        verified=json.loads(receipt.read_text())
        if controls.digest(engine)!=verified['engine'] or controls.digest(image)!=verified['artifact']:
            raise ValueError('stale benchmark worker')
        output=folder/'totals.bin'
        stamp=controls.invoke(cmd+['timing',label,mode,str(n),str(workers),output],folder,env=env)
        worker=controls.last_json(folder/'stdout.log')
        checked=controls.verify_values(output,expected,n)
        if (worker['image'].lower()!=verified['artifact'] or worker['n']!=n or worker['threads']!=workers
                or worker['output'].lower()!=checked['output_sha256'] or worker['columns']!=expected.shape[1]):
            raise ValueError('wrong timing receipt')
        result=dict(case=case,mode=mode,runs_s=worker['runs_s'],outputs=[worker['output'].lower()]*3,
                    verified_output=checked['output_sha256'],flags=worker['flags'],artifact=controls.digest(image),
                    verified_artifact=verified['artifact'],checked=checked,worker=worker,stamp=stamp)
    controls.append(root/'nativebench.jsonl',result)
    return result


if __name__=='__main__':
    root=Path(os.environ['RUN'])
    if sys.argv[1]=='driver':
        stage_cs(root)
    else:
        for case in sys.argv[1:]:
            for mode in manifest.modes:
                print(case,mode,csharp(root,case,mode,1)['checked'],flush=True)


def julia(root,case,mode,workers,n=None):
    # The lock lives outside the replaceable tree, even while archiving it.
    parent=root/'portfolio'/case/'J'
    parent.mkdir(parents=True,exist_ok=True)
    with (parent/(mode+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _julia(root,case,mode,workers,n)


def _julia(root,case,mode,workers,n):
    """Use exactly the checked revision for the benchmark-width report."""
    model=manifest.product(case)
    work=root/'portfolio'/case/'J'/mode
    checked=root/'screen/J'/case/mode/'artifacts/revision.jl'
    folder=work/'runs'/str(time.time_ns())
    engine=work/'tree/native-performance-recovery/jl'
    if n is None:
        if work.exists():
            work.rename(work.with_name(mode+'-'+str(time.time_ns())))
        controls.invoke(['bash',STUDY/'platform-choice/jl/stage.sh',work/'tree'],work/'stage',env=dict(os.environ,POC7_REPORT_MODE=mode))
        change(engine/'main.jl','1:(mode == "recursive" ? 3 : 1)','1:3')
    env=dict(os.environ,POC5_JULIA_ARTIFACTS=str(folder/'artifacts'),
             POC5_JULIA_SCRATCH=str(work),POC5_JULIA_EDIT=str(checked))
    width=22 if case=='amount2-2' else controls.PRODUCTS[model][3]
    label='ulsg-base' if case=='S-fee' else case
    receipt=work/'validated.json'
    if n is None:
        cmd=['verify-bench',label,mode,folder/'report',str(width)]
    else:
        cmd=['timing',label,mode,str(workers),str(n),folder/'totals.bin',str(width)]
    stamp=controls.invoke(['bash',engine/'replay.sh',*cmd],folder,env=env,timeout=600)
    artifact=(folder/'artifacts/artifact.sha256').read_text().strip()
    if (folder/'artifacts/revision.jl').read_bytes()!=checked.read_bytes():
        raise ValueError('revision drift')
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected=ref['values'][:,:width]
        if n is None:
            for field in ('ids','flags'):
                if not np.array_equal(ref[field].ravel(),np.fromfile(folder/'report'/(field+'.bin'),'<i8')):
                    raise ValueError(field)
    checked_values=controls.verify_values(folder/('report/values.bin' if n is None else 'totals.bin'),expected,n)
    result=dict(case=case,mode=mode,artifact=artifact,stamp=stamp,checked=checked_values)
    if n is None:
        receipt.write_text(json.dumps(result))
    else:
        worker=controls.last_json(folder/'stdout.log')
        if (worker['workers'],worker['policies'],worker['columns'],worker['artifact_sha256'])!=(workers,n,width,artifact):
            raise ValueError('wrong Julia worker')
        result.update(worker=worker,runs_s=worker['runs_s'],outputs=[worker['output_sha256']]*3,
                      verified_output=checked_values['output_sha256'],flags=worker['flags'],
                      verified_artifact=json.loads(receipt.read_text())['artifact'])
    if n is not None and artifact != result['verified_artifact']:
        controls.append(root/'jbench-rejected.jsonl',result)
        raise ValueError('Julia timing artifact differs from checked worker')
    controls.append(root/'jbench.jsonl',result)
    return result
