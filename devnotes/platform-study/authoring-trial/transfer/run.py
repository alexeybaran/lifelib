"""Live callbacks into a standalone model slice. Never consumes reference data in a callback."""
import functools
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import numpy as np
from transfer import transfer

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from lower import prepare,e
from regression import Model,errors


def project(root, book, schema, cmd):
    model = Model(root,book,False)
    native = model.policy
    calls = 0
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as p:
        def policy(i):
            ns = native(i)
            @functools.cache
            def expenses(t):
                nonlocal calls
                calls += 1
                args = [ns['is_active'](t),ns['expense_acq'],ns['pols_new_biz'](t),
                        ns['expense_maint'],ns['inflation_factor'](t),ns['pols_if'](t)]
                print(*map(float,args),file=p.stdin,flush=True)
                return float(p.stdout.readline())
            ns['expenses'] = expenses
            return ns
        model.policy = policy
        out = np.zeros((3,16,12))
        for i in range(3):
            ns = policy(i)
            for t in range(12):
                for j,q in enumerate(schema['quantities']):
                    name,*args = schema['calls'][q]
                    out[i,j,t] = ns[name](t,*(ns[a] for a in args))
        p.stdin.close()
        assert p.wait(timeout=10)==0 and not p.stdout.read()
    return out, calls


with tempfile.TemporaryDirectory() as work:
    root = Path(work)
    _,book,s = e.stage(root,'myga','base')
    for f in ('Program.cs','Transfer.csproj'):
        shutil.copy(here/f,root)
    subprocess.run(['dotnet','build','--disable-build-servers','-c','Release'],
                   cwd=root,check=True,stdout=sys.stderr)
    results = {}
    for language, command in [('py',[sys.executable,here/'expenses.py']),
                              ('cs',['dotnet',root/'bin/Release/net10.0/Transfer.dll']),
                              ('jl',['julia','--startup-file=no',here/'expenses.jl'])]:
        got,n = project(root,book,s,command)
        expected = transfer(book,s)
        mismatch = int(errors(expected,got).sum())
        assert not mismatch and n==36
        source = e.read(root/'formulas.json')['Projection']
        cells = {'expenses':source['expenses'].rstrip()+' + fee_by_amount(pols_if(t))',
                 'fee_by_amount':'def fee_by_amount(x: float) -> float: return 0.1875 * x'}
        try:
            prepare(root,cells)
        except ValueError as ex:
            assert str(ex)=='wrong ownership'
            results[language]=dict(native_slice='pass', calls=n, shape=got.shape, entries=got.size,
                                  mismatch=mismatch,max_error=float(abs(expected-got).max()),
                                  id_row0_month0_net=float(got[0,10,0]),
                                  common_lowering='safe refusal',reason=str(ex))
        else:
            raise RuntimeError('unexpected acceptance')
    print(json.dumps(results,indent=2))
