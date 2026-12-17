"""Reproducible simplification trials on private stages. Leave baseline sources intact."""
import difflib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import ledger
import trial

HERE=Path(__file__).resolve().parent
STUDY=HERE.parents[1]
P5=STUDY/'native-performance-recovery'


def replace(path,first,last,new):
    src=path.read_text()
    if src.count(first)!=1:
        raise ValueError(f'changed anchor in {path}')
    start=src.index(first)
    end=src.index(last,start)
    path.write_text(src[:start]+new+src[end:])


def run(root,route):
    work=Path(tempfile.mkdtemp(dir=root))
    repo=work/'study'
    native=repo/P5.name
    native.mkdir(parents=True)
    for folder in ('native-study','verified','round2','end-to-end-trial','authoring-trial','gpu-pilot'):
        (repo/folder).symlink_to(STUDY/folder)
    lang={'P':'p','C':'cs','J':'jl'}[route]
    original=HERE.parent/'p' if route=='P' else P5/lang
    dest=repo/'platform-choice/p' if route=='P' else native/lang
    shutil.copytree(original,dest)
    env=dict(os.environ,POC5_OUT=str(work/'native'),POC4_BOOKS=str(root/'books'),
             POC5_JULIA_SCRATCH=str(work))
    if route=='P':
        # Python's native structural matching enforces exact arity including
        # keyword arguments. Keep the entire guard and terminal return checks.
        file=dest/'normalize.py'
        replace(file,'        if (f.body and','            tail =', '''        match f.body:
            case [ast.If(body=[ast.Raise()]) as guard, *_]:
                pass
            case _:
                guard = None
        if guard is not None:
''')
        replace(file,'                if not (isinstance(branch','            f.body =', '''                match branch:
                    case ast.If(test, [ast.Return(answer)], []):
                        value = ast.IfExp(test, answer, value)
                    case _:
                        raise ValueError(f'{name}: unsupported partial branch')
''')
    elif route=='C':
        # Preserve the legacy closure API but share epoch, cycle and cancellation logic.
        file=dest/'Runtime.cs'
        replace(file,'    readonly Dictionary<K,V> values','// Sparse keys', '''    readonly SparseMemo<K,V> entries = new();
    public V Sparse(long epoch,K key,Func<V> compute)
    {
        if(entries.TryRead(epoch,key,out var value)) return value;
        try { value=compute(); entries.Set(key,value); return value; }
        catch { entries.Cancel(key); throw; }
    }
}

''')
    else:
        file=dest/'loop.jl'
        replace(file,'        statements = filter(x -> !(x isa LineNumberNode), c.body.args)\n        length(statements) == 1',
                '        expression isa Expr', '        expression = single_return(c)\n')
    src=original/file.name
    name=str(src.relative_to(STUDY))
    patch=''.join(difflib.unified_diff(src.read_text().splitlines(True),file.read_text().splitlines(True),
                                       'a/'+name,'b/'+name,n=1))
    (root/f'simplify-{route}.patch').write_text(patch)
    def count(f):
        return len(ledger.code_lines(f.read_text(),f.suffix[1:]))
    receipt=dict(route=route,file=name,baseline=trial.screen.verify.digest(src),
                 amended=trial.screen.verify.digest(file),before=count(src),after=count(file),
                 added=sum(line.startswith('+') for line in patch.splitlines())-1,
                 removed=sum(line.startswith('-') for line in patch.splitlines())-1)
    if route=='C':
        subprocess.run(['bash',dest/'replay.sh','build-driver'],env=env,check=True)
    if route=='J':
        main=dest/'main.jl'
        main.write_text(main.read_text().replace(', keys(m.DEFINITIONS)',', Base.keys(m.DEFINITIONS)'))
    results={}
    for case in {'P':['V-elif','V-guard-year','V-current-fee'],
                 'C':['myga-base','ulsg-base','amount2-2'],'J':['myga-base','ulsg-base','amount2-2']}[route]:
        folder=work/case
        folder.mkdir()
        report=folder/'report'
        if route=='P':
            cmd=['bash',dest/'run.sh',case,'cpu',report]
        elif route=='J':
            cmd=['bash',dest/'replay.sh','verify',case,'cpu',report]
        else:
            driver=work/'native/cs/driver'
            env.update(CS_CACHE='legacy',CS_MODE='recursive',CS_REPORT='full')
            cmd=['dotnet',driver/'bin/Trial.dll',driver,folder,case.removesuffix('-2')]
            report=folder/'recursive'/case
        proc=subprocess.run(cmd,env=env,capture_output=True,text=True)
        if proc.returncode:
            raise RuntimeError((case,proc.stdout[-600:],proc.stderr[-600:]))
        validated=trial.screen.check.validate(report,case,root/'gold')
        results[case]=validated['hashes']
        print(route,case,'pass',flush=True)
    (root/f'simplify-{route}.json').write_text(json.dumps(dict(receipt,results=results),
                                                          sort_keys=True,indent=2)+'\n')


if __name__=='__main__':
    for route in sys.argv[1:] or 'PCJ':
        run(Path(os.environ['RUN']),route)
