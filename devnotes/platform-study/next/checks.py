from regression import here,e,np,json,tempfile,Path
import shutil, subprocess
from risk import probe

def complete(root):
    for group in ('review','smoke','full'):
        cases=e.RULES['full' if group=='full' else 'smoke']
        for case in cases:
            path=root/'evidence'/group/(case.replace('/','-')+'.json')
            full=group=='full'
            books=['shipped','256','timing'] if full and case.endswith('/base') else ['shipped']
            expected=[(b,w) for b in books for w in ([1,4] if full else [1])]
            rows=e.read(path)['runs']
            actual=[(r['book'],r['workers']) for r in rows]
            if sorted(actual)!=sorted(expected) or any(
                not r['ok'] or r['model']!=case.split('/')[0] or r['precision']!='f64'
                or r['errors']['flags'] or not r['hashes'] for r in rows):
                raise ValueError((path,actual,expected))

def archive():
    complete(e.HERE)
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'verified'
        shutil.copytree(e.HERE,root,ignore=shutil.ignore_patterns('build','__pycache__'))
        p=root/'evidence/smoke/va-lag2.json'
        obj=e.read(p)
        r,=obj['runs']
        for runs in ([],[r,r],[dict(r,workers=4)]):
            obj['runs']=runs
            p.write_text(json.dumps(obj))
            subprocess.run(['python','audit.py'],cwd=root,check=True)
            try: complete(root)
            except ValueError as ex: print('rejected',ex)
            else: raise AssertionError('false acceptance')

def ledger(module):
    ref=e.read(here/'ledger.json')
    leg=probe.assets[2]
    values=[probe.scalar(leg,47,1)[0]*1.0308,probe.batch([leg],47,1)[0,0]*1.0308]
    print('undiscounted',values,'settlement',module.settlement(leg,47),flush=True)
    np.testing.assert_allclose(values,.08,rtol=0,atol=1e-12)
    cash=[]
    for kind in ('swap','fixed','float'):
        item=probe.Leg(kind,kind,100,ref['due'])
        flows=[n*module.settlement(item,47) for n in (1,-1)]
        np.testing.assert_allclose(flows,ref[kind],rtol=0,atol=1e-12)
        assert module.settlement(item,59)==0
        cash.extend(ref['opening']+x for x in flows)
    np.testing.assert_allclose(cash,ref['following'],rtol=0,atol=1e-12)
    print('following cash',cash)

if __name__=='__main__':
    archive()
    ledger(probe)
