"""Small executable probes of the input domain and native numeric contracts."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parents[1]
P5 = HERE.parent/'native-performance-recovery'
sys.path[:0] = [str(HERE.parent/'end-to-end-trial/eval'),str(HERE.parent/'end-to-end-trial/py')]
import check
from reference import require

ID = 2**53
ARGS = [(ID+1,True),(ID,True),(ID+1,False)]


def native(root,w,lang,case):
    ext = 'cs' if lang=='C' else 'jl'
    cs = lang=='C'
    original = root/'screen'/lang/'amount2-2/recursive/artifacts'/('Source.cs' if cs else 'revision.jl')
    source = original.read_text()
    driver = root/'native/cs/driver'
    env = dict(os.environ,CS_MODE='recursive',CS_REPORT='full',POC5_JULIA_SCRATCH=str(w))
    book = HERE.parent/'round2/va-inputs'
    if case=='width10':
        shutil.copytree(book/'data',w/'data')
        path = w/'data/fund_sub_count.bin'
        vector = np.fromfile(path,'<i8')
        vector[1]=10
        vector.tofile(path)
    elif case=='keys':
        if cs:
            old='private double FeeByAmount(double x) => 0.02 * x;'
            new='private double Levy(double x, long key, bool paid) => paid && key == 9007199254740993L ? 0.02*x : 0;'
            term='FeeByAmount(Premiums(month - 2))'
            calls=[f'Levy(Premiums(month - 2), {i}L, {str(b).lower()})' for i,b in ARGS]
        else:
            old='function fee_by_amount(x::Float64)::Float64; return 0.02*x; end'
            new='function levy(x::Float64, key::Int, paid::Bool)::Float64; return paid && key == 9007199254740993 ? 0.02*x : 0; end'
            term='fee_by_amount(premiums(t - 2))'
            calls=[f'levy(premiums(t - 2), {i}, {str(b).lower()})' for i,b in ARGS]
        require(source.count(old)==source.count(term)==1,'template drift')
        source=source.replace(old,new).replace(term,' + '.join(calls))
    else:
        old='FeeByAmount(double x)' if cs else 'fee_by_amount(x::Float64)'
        replacement='FeeByAmount(long x)' if cs else 'fee_by_amount(x::Int)'
        if case=='wide':
            replacement='fee_by_amount(x::Real)'
            source=source.replace('0.02*x','0.01*x')
        require(source.count(old)==1,'signature drift')
        source=source.replace(old,replacement)
    if cs:
        d=w/'driver'
        d.mkdir()
        for path in [*driver.glob('*.json'),*driver.glob('*.cs')]:
            shutil.copyfile(path,d/path.name)
        if case=='width10':
            dest = d/'books/va'
            dest.mkdir(parents=True)
            (dest/'data').symlink_to(w/'data')
            for path in (driver/'books/va').glob('*.json'):
                shutil.copyfile(path,dest/path.name)
        else:
            (d/'books').symlink_to(driver/'books')
        edited=d/'edit-amount2.cs'
        cmd=['dotnet',driver/'bin/Trial.dll',d,w,'amount2']
        report=w/'recursive/amount2-2'
    else:
        edited=w/'edited.jl'
        env['POC5_JULIA_EDIT']=str(edited)
        report=w/'report'
        engine=P5
        if env.get('POC7_HANDOVER')=='1':
            subprocess.run(['bash',HERE/'jl/stage.sh',w/'tree'],env=env,check=True)
            engine=w/'tree/native-performance-recovery'
        cmd=['bash',engine/'jl/replay.sh','verify','amount2-2','recursive',report]
        if case=='width10':
            cmd.append(w/'data')
    edited.write_text(source)
    run=subprocess.run(cmd,env=env,capture_output=True,text=True,cwd=w)
    row=dict(route=lang,case=case,source=check.e.digest(edited),exit=run.returncode)
    if case in ('keys','wide'):
        require(run.returncode==0,run.stderr[:500],run.stdout[-600:])
        checked=check.validate(report,'amount1-2' if case=='wide' else 'amount2-2',root/'gold')
        row.update(status='pass',hashes=checked['hashes'])
    else:
        detail=run.stderr or run.stdout
        expected = ['fund_sub_count','subaccount width'] if case=='width10' else ['CS1503','no method matching','cannot convert']
        require(run.returncode and not report.exists() and any(s in detail for s in expected),detail[:700])
        row.update(status='refused',diagnostic=detail[:600])
    print(json.dumps(row),flush=True)


def python_checks(root):
    import type_probe
    from worker import domain
    from fixtures import array
    with tempfile.TemporaryDirectory() as tmp:
        book=Path(tmp)/'book'
        shutil.copytree(root/'books/3',book)
        domain(book)
        array(book,'fund_sub_count','r+')[1]=10
        try:
            domain(book)
        except ValueError as exc:
            print(json.dumps(dict(route='P',case='width10',status='refused',diagnostic=str(exc))))
        else:
            raise ValueError('bad width accepted')
        type_probe.WORK=Path(tmp)
        type_probe.compiler.revision=type_probe.change
        for case in ('typed_narrow','typed_return'):
            print(json.dumps(dict(route='P',case=case,status='refused',
                                  diagnostic=type_probe.reject(case))),flush=True)


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    for lang in sys.argv[2:] or 'PCJ':
        if lang=='P':
            python_checks(root)
            continue
        for name in ['width10','keys','narrow']+(['wide'] if lang=='J' else []):
            with tempfile.TemporaryDirectory() as tmp:
                native(root,Path(tmp),lang,name)
