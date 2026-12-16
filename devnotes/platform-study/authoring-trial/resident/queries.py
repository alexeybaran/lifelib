"""External clients of the native APIs. No shared compiler modifications."""
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np

HERE=Path(__file__).resolve().parent
A=HERE.parent
study=A.parent
sys.path.insert(0,str(A/'py'))
import route
sys.path.insert(0,str(study/'verified/julia'))
import run

def python_client(gold):
    base=route.Model(route.BOOK,route.BOOK,False)
    def checked(model,case):
        ns=model.policy(5)
        for t,y in enumerate(gold[case]):
            x=ns['net_cf'](t)
            if not np.isfinite(x) or (not y and x) or abs(x-y)>1e-6+1e-10*abs(y):
                raise ValueError((case,t,x,y))
        return ns
    for i in range(6):
        before=time.monotonic()
        model=route.activate(base,route.definitions('month1'))
        a=checked(model,'month1')
        warm=time.monotonic()
        for _ in range(1000):
            assert a['net_cf'](2)==gold['month1'][2]
        edit=time.monotonic()
        model=route.activate(base,route.definitions('month2'))
        b=checked(model,'month2')
        live=time.monotonic()
        c=checked(route.activate(model,({},dict(phi_glwb_curr=.0135))),'override')
        end=time.monotonic()
        print(json.dumps(dict(route='py',i=i,load=warm-before,query=(edit-warm)/1000,
                              edit=live-edit,assumption=end-live)),flush=True)
        a.clear()
        b.clear()
        c.clear()

def main(work,tmp):
    gold={}
    for case in ('month1','month2','override'):
        with np.load(work/(case+'-2.npz')) as ref:
            gold[case]=ref['raw'][5,13,:720]
            gold[case].tofile(tmp/case)
    python_client(gold)
    shutil.copy(A/'cs/Route.csproj',tmp)
    shutil.copy(HERE/'Program.cs',tmp)
    port=study/'native-study/cs'
    (tmp/'NativeStudy').mkdir()
    for f in [*port.glob('*.cs'),port/'NativeStudy.csproj']:
        shutil.copy(f,tmp/'NativeStudy')
    subprocess.run(['dotnet','build','-c','Release','--disable-build-servers'],cwd=tmp,
                   check=True,stdout=sys.stderr)
    subprocess.run(['dotnet',tmp/'bin/Release/net10.0/Route.dll',work/'cs2',tmp],cwd=A/'cs',check=True)
    (tmp/'inputs.jl').write_text(run.constructors())
    (tmp/'report.jl').write_text('')
    subprocess.run(['julia','--startup-file=no','-O1',HERE/'queries.jl',run.NATIVE/'julia',
                    run.BOOK/'data',tmp,work/'jl2'],check=True)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as d:
        main(Path(sys.argv[1]),Path(d))
