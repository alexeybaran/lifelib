import os
import subprocess
import sys
import time
from worker import *

def native(work,route,cases,script=None,edits=None):
    for w in [2,3,4]:
        group=[c for c in cases if w in widths(c)]
        if not group: continue
        out=work/(route+str(w))
        out.mkdir(exist_ok=True)
        env=os.environ.copy()
        env.pop('POC_BOOK',None)
        if edits: env["POC_EDITS"]=str(edits)
        if w!=2: env['POC_BOOK']=str(bookpath(work,group[0],w,None))
        start=time.monotonic()
        subprocess.run([sys.executable,script or HERE/route/'route.py',out,*group],check=True,env=env)
        print(route,w,'resident sequence wall',time.monotonic()-start,flush=True)
        for case in group:
            data=e.read(out/(case+'.json'))
            key=f'{case}-{w}'
            files=[out/(case+ext) for ext in ('.bin','.i64','.ids')]
            check(data['cells']==e.read(work/(route+'2')/(case+'.json'))['cells'],'book-dependent compilation')
            stats=verify(work,key,files,e.read(e.PILOT.parent/'round2/va-inputs/results.json')['quantities'],True)
            save(work/f'native-{route}-{key}.json',dict(**stats,author=e.digest(out/(case+'.json'))))
            print('verified',route,key,flush=True)

if __name__=='__main__':
    native(Path(sys.argv[1]),sys.argv[2],sys.argv[3:] or CASES)
