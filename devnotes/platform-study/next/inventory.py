"""Reconcile staged inputs against trial receipts without using them to generate models."""
from regression import *
import difflib,subprocess
roots={}
for p in (e.HERE/'build').glob('tmp*/cpp/build/va/f64/bin/pilot'):
    root=p.parents[5]
    if (root/'formulas.json').is_file():
        roots[e.digest(p)]=(root,p)
base=e.read(here.parent/'round2/va-inputs/formulas.json')['Projection']
for path in sorted(Path('receipts').glob('*.json')):
    if path.name=='sessions.json': continue
    r=e.read(path)
    if r['binary'] not in roots: continue
    root,binary=roots[r['binary']]
    assert r['source']==e.digest(root/'formulas.json') and r['header']==e.digest(binary.parent/'model.h')
    src=e.read(root/'formulas.json')['Projection']
    print(path, r['binary'], 'header lines',len((binary.parent/'model.h').read_text().splitlines()))
    for k in sorted(src):
        if src[k]!=base.get(k):
            print(''.join(difflib.unified_diff(base.get(k,'').splitlines(True),src[k].splitlines(True),k,path.stem+'/'+k,n=1)))
    if path.stem=='fix-base':
        print(subprocess.check_output(['ldd',binary],text=True))
        print('generated files',sorted(x.name for x in binary.parent.iterdir()))
        print('source files',sorted(str(x.relative_to(root)) for folder in ('cpp','looptool') for x in (root/folder).rglob('*') if x.is_file() and 'build' not in x.relative_to(root).parts and x.suffix!='.pyc'))
