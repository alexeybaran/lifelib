"""Reapply each isolated deletion and verify route receipts, with no production credit."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from cost_sources import git

TRIAL_PIN="5e39f9b6b14b9022fea3fc3dd25dd6ae01a73cee"


def reductions(study,dest,measure):
    raw=Path(__file__).resolve().parent/'evidence'
    rows=[]
    for route in 'PCJ':
        name='simplify-'+route
        receipt=json.loads((raw/(name+'.json')).read_text())
        patch=(raw/(name+'.patch')).read_bytes()
        source=receipt['file']
        if source.startswith('/') or '..' in Path(source).parts:
            raise ValueError('invalid reduction path')
        if not patch.startswith(f'--- a/{source}\n+++ b/{source}\n'.encode()) or patch.count(b'\n+++ b/')!=1:
            raise ValueError('wrong reduction target')
        before=git(study,'show',TRIAL_PIN+':devnotes/platform-study/'+source)
        with tempfile.TemporaryDirectory(dir=dest) as folder:
            copy=Path(folder)/source
            copy.parent.mkdir(parents=True,exist_ok=True)
            copy.write_bytes(before)
            subprocess.run(['git','apply','--no-index','-'],cwd=folder,input=patch,check=True)
            after=copy.read_bytes()
        counts=[]
        for data,version,label in [(before,'baseline','before'),(after,'amended','after')]:
            if hashlib.sha256(data).hexdigest()!=receipt[version]:
                raise ValueError('stale reduction '+source)
            occupied,sloc,_=measure(data.decode(),Path(source).suffix[1:])
            if receipt[label]!=len(occupied):
                raise ValueError('reduction count '+source)
            counts.append(len(sloc))
        removed=sum(s.startswith(b'-') for s in patch.splitlines()[2:])
        added=sum(s.startswith(b'+') for s in patch.splitlines()[2:])
        if (receipt['route'],receipt['added'],receipt['removed'])!=(route,added,removed):
            raise ValueError('reduction receipt '+source)
        rows.append(dict(route=route,baseline=TRIAL_PIN,file=source,patch_sha256=hashlib.sha256(patch).hexdigest(),
                         before_sloc=counts[0],after_sloc=counts[1],raw_removed=removed,raw_added=added,
                         sloc_change=counts[1]-counts[0],checked_reports=len(receipt['results']),
                         credited=0))
    with (dest/'cost_reductions.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    return rows


def verify_python_staging(study, dest):
    """Apply the wide overlays to isolated editable inputs without running a compiler."""
    import ast
    import os
    import shutil
    import incumbent
    import p_experiment
    import p_wide
    from cost_sources import FREEZE

    archive=study/'gpu-pilot/backends/results-laptop/followup/item1-cpp-caching/scripts/cpp_patch.py'
    pinned=git(study,'show',FREEZE['base']+':devnotes/platform-study/'+str(archive.relative_to(study)))
    if p_experiment.ARCHIVE!=archive or archive.read_bytes()!=pinned:
        raise ValueError('unexpected C++ overlay origin')
    for name in ('gen.py','host/pilot.cpp','run.sh'):
        target=dest/'cpp'/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(study/'gpu-pilot/backends/cpp'/name,target)
    env={}
    result=p_wide.cpp_stage(dest,env)
    for field,path in [('archive',archive),('generator',dest/'cpp/gen.py'),
                       ('host',dest/'cpp/host/pilot.cpp'),('patch',dest/'wide.patch')]:
        if result[field]!=hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError('stale C++ overlay '+field)
    source=(dest/'cpp/gen.py').read_text()
    ast.parse(source)
    if env.get('PILOT_SPEED')!='cache,hist' or 'self.cached_site(' in source or any(
            x not in source for x in ('def memo_site(', 's->spmv_{i} = 0;', 's->sph{age}_{nm} = 0;')):
        raise ValueError('unexpected C++ cache transformation')
    if 'tot[tq * PILOT_NQ + q] += o[q];' not in (dest/'cpp/host/pilot.cpp').read_text():
        raise ValueError('missing C++ reduction transformation')

    src=dest/'pilot/incumbent/src'
    incumbent.extract(os.environ['KIT'],FREEZE['toolkit'],dest,'pilot/incumbent/src')
    incumbent.instrument(src)
    p_wide.recursive_stage(src)
    for file,markers in [('gather_gen.py',('invalid native projection extent','out[{q}, t] += p.')),
                         ('myga.py',('finally:', 'del p, model.Projection[i]', 'foreign gather')),
                         ('sec_run.py',('acc = outputs(model, i, acc)',))]:
        text=(src/file).read_text()
        ast.parse(text)
        if any(marker not in text for marker in markers):
            raise ValueError('missing gather transformation '+file)
    # The pooled variant injects a generator directly from p_wide.py.
    # Require exactly that body and the private worker lifecycle in its callers.
    import inspect
    p_wide.turbo_stage(src)
    for file,markers in [('gather_gen.py',(inspect.getsource(p_wide.turbo_gather),'    turbo_gather(build, name, lines)')),
                         ('myga.py',('gather(p, out, i)','foreign gather')),
                         ('sec_run.py',('slots[i] = slots.pop(i-1)','del base[i]'))]:
        text=(src/file).read_text()
        ast.parse(text)
        if any(text.count(marker)!=1 for marker in markers):
            raise ValueError('missing or duplicate pooled gather transformation '+file)
    return archive.relative_to(study).as_posix()
