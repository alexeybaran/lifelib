"""Apply one evaluator change to a fresh copy. Reuse verified public executables only for unchanged sources."""
from concurrent.futures import ThreadPoolExecutor
import os
import shutil
import subprocess
import time
from collect import *
from fixtures import generate
from native import native
from mutations import faults

def repeat(work,route,case,rerun):
    entry=e.read(work/f'{route}-{case}.json')
    root=Path(entry['stage'])
    exe=root/'cpp/build/va/f64/bin/pilot'
    expected=identity(root,exe)
    check(all(entry[k]==v for k,v in expected.items()),'stale public artifact')
    for item in entry['runs']:
        width=item['key'].split('-')[-1]
        author=route+width+'/'+case+'.json'
        old,new=e.read(work/author),e.read(rerun/author)
        check(all(old[k]==new[k] for k in ['cells','refs']),'public author changed')
        book=Path(item['worker']['data'])
        out=rerun/(route+'-'+item['key'])
        result,revision=execute(root,exe,book,out,expected)
        check(revision==item['input'],'different input')
        files=[out/x for x in ('va_results.bin','discrete_shipped.bin','policy.bin')]
        stats=verify(work,item['key'],files,entry['columns'])
        check(stats['hashes']==item['hashes'],'different repeat')
        yield dict(key=item['key'],route=route,worker=result,revision=expected,**stats)

def challenge(public,name,dest):
    import holdouts
    start=time.monotonic()
    work=public/name
    work.mkdir()
    edits=HERE/'edits'/name
    if name=='h2':
        stage=work/'fixture'
        stage.mkdir()
        _,b,s=e.stage(stage,'va','base')
        target=work/'hidden'
        target.mkdir()
        book=holdouts.book(target,b)
        if book!=target/'book': shutil.copytree(book,target/'book')
    for w in ['3','4']: (work/w).symlink_to(public/w)
    for case in CASES:
        for w in widths(case):
            for ext in ['json','npz']:
                p=work/f'{case}-{w}.{ext}'
                p.symlink_to(public/p.name)
    generate(work,name)
    def one(route):
        # A temporary sibling keeps relative imports and the pin unchanged.
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            model=Path(tmp)/'model.py'
            shutil.copy(HERE/'py/model.py',model)
            if route=='py':
                subprocess.run(['patch',model,edits/'model.patch'],check=True)
            for w in widths(name):
                out=work/(route+str(w))
                out.mkdir()
                if route=='cs': shutil.copy(edits/(name+'.cs'),out)
            oscript=HERE/route/'route.py'
            if route=='py':
                for f in ('route.py','bind.py'): shutil.copy(HERE/route/f,tmp)
                oscript=Path(tmp)/'route.py'
            # The alternate holdout book is distinct from the public width-three fixture.
            native(work,route,[name],script=oscript,edits=edits)
            trial(work,route,name)
            print(route,name,'verified after',time.monotonic()-start,flush=True)
            native(work,route,CASES,script=oscript)
            return [r for c in CASES for r in repeat(public,route,c,work)]
    with ThreadPoolExecutor(3) as pool:
        rows=sum(pool.map(one,ROUTES),[])
    runset([(r,f'{c}-{w}') for r in ROUTES for c in CASES for w in widths(c)],
           [(x['route'],x['key']) for x in rows])
    faults(public)
    collect(work,[name],dest)
    save(dest/'public-repeat.json',dict(elapsed=time.monotonic()-start,runs=rows,
         native=[e.read(work/f"native-{x['route']}-{x['key']}.json") for x in rows]))

if __name__=='__main__': challenge(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
