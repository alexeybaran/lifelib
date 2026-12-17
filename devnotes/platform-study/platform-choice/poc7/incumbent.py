"""Rebuild the archived recursive hurdle and replay live Projection edits through mx2cy."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import manifest

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
sys.path.insert(0,str(STUDY/'native-performance-recovery'))
import controls

PINS = {'modelx':'1b82902f48fe980521fff0899af6b1916758162e',
        'modelx-cython':'3d1d955bcc5d1e2ab057fabb1c73a36b2a6cd4c9',
        'lifelib':'e31f07ffd5aec1d5a8644b3df9054812dfa204d6'}
CONTROL = {
    'myga-transfer': ('return acquisition + maintenance * pols_if(t)', '0.1875 * pols_if(t)'),
    'amount2-2': ('return (acq + per_contract + per_av) * pols_if(t)',
                  '(0.02 * premiums(t - 2) if t >= 2 else 0.0)'),
    'S-fee': ('+ expense_claim * pols_death(t))', '(pols_if(t) / 8.0 if grace_mth(t) > 0 else 0.0)'),
}


def extract(repo, commit, dest, *paths):
    dest.mkdir(parents=True,exist_ok=True)
    with subprocess.Popen(['git','-C',repo,'archive',commit,*paths],stdout=subprocess.PIPE) as archive:
        subprocess.run(['tar','-x','-C',dest],stdin=archive.stdout,check=True)
        if archive.wait():
            raise ValueError('missing pinned source')


def change(file, before, after):
    text=file.read_text()
    if text.count(before)!=1:
        raise ValueError(f'not a unique anchor in {file}: {before}')
    updated=text.replace(before,after)
    file.write_text(updated)
    return ''.join(difflib.unified_diff(text.splitlines(True),updated.splitlines(True),
                                       'a/'+file.name,'b/'+file.name))


def instrument(src):
    # Compare every output after stopping the clock. Preserve the actual stock reduction.
    worker=src/'sec_run.py'
    text=worker.read_text()
    mark='            runs.append(time.perf_counter() - t0)'
    if text.count(mark)!=2:
        raise ValueError('changed runner')
    worker.write_text(text.replace(mark,mark+'''
            import hashlib
            value = rows[0] if total else rows
            if r == 0:
                digests = []
            digests.append(hashlib.sha256(np.asarray(value, dtype='<f8').tobytes()).hexdigest())
            if digests[-1] != digests[0] or (total and r and rows[1] != first[1]):
                raise ValueError('non-repeatable output')''').replace(
        '    return first, {',"""    import json
    Path(os.environ['P7_RECEIPT']).write_text(json.dumps(dict(
        workers=threads, pids=[os.getpid()] if threads==1 else [p.pid for p in procs],
        runs_s=runs[1:], outputs=digests[1:], warmup=digests[0])))
    return first, {"""))
    change(src/'myga.py','        from sec_gather import gather','''        from sec_gather import gather
        import hashlib, sec_gather
        path = Path(sec_gather.__file__).resolve()
        if path.parent != build.resolve() or path.suffix != '.so' or gather.__module__ != 'sec_gather':
            raise ValueError('foreign gather')
        if hashlib.sha256(path.read_bytes()).hexdigest() != os.environ['P7_GATHER']:
            raise ValueError('stale gather')''')
    change(src/'myga.py','        gather = None',"        raise RuntimeError('missing native gather')")


def setup(root):
    inc=root/'inc'
    src=inc/'src'
    src.mkdir(parents=True,exist_ok=True)
    for project,pin in PINS.items():
        dest=src/project
        if project=='lifelib':
            extract(controls.ROOT,pin,dest,'lifelib')
            continue
        if not dest.exists():
            subprocess.run(['git','clone','--no-checkout',f'https://github.com/alexeybaran/{project}.git',dest],check=True)
            subprocess.run(['git','-C',dest,'checkout','--detach',pin],check=True)
        if subprocess.check_output(['git','-C',dest,'rev-parse','HEAD'],text=True).strip()!=pin:
            raise ValueError('wrong source '+project)
        subprocess.run(['git','-C',dest,'diff','--exit-code','HEAD'],check=True)
    env=dict(os.environ,UV_CACHE_DIR=str(root/'cache'),UV_PYTHON_INSTALL_DIR=str(root/'python'),
             UV_SYSTEM_CERTS='true')
    if not (inc/'venv').exists():
        subprocess.run(['uv','venv','--managed-python','--python','3.13',inc/'venv'],env=env,check=True)
    subprocess.run(['uv','pip','install','--python',inc/'venv/bin/python','-r',HERE/'incumbent.txt',
                    src/'modelx',src/'modelx-cython'],env=env,check=True)


def stage(root,case,side,work):
    model=manifest.product(case)
    key=controls.PRODUCTS[model][1]
    package=work/'pilot-package'
    extract(os.environ['KIT'],controls.PINS['KIT_REVISION'],work,'pilot/incumbent','pilot-package/models')
    inputs=package/(key+'-inputs')
    shutil.copytree(STUDY/'round2'/inputs.name,inputs)
    if case=='amount2-2':
        results=inputs/'results.json'
        spec=json.loads(results.read_text())
        for field in ('lapse_wd_factor','bonus_pp'):
            spec['quantities'].append(field)
            spec['calls'][field]=[field]
        results.write_text(json.dumps(spec))
    src=work/'pilot/incumbent/src'
    instrument(src)
    if side=='H' and case in CONTROL:
        path,=list((package/'models').glob('*/'+model.upper()+'_US_SEC/Projection/__init__.py'))
        anchor,fee=CONTROL[case]
        (work/'control.diff').write_text(change(path,anchor,anchor+' + '+fee))
    if side=='F':
        artifacts=root/'screen/P'/case
        live=artifacts/'recursive/artifacts/effective.json'
        if live.read_bytes()!=(artifacts/'cpu/artifacts/effective.json').read_bytes():
            raise ValueError('mode source mismatch')
        shutil.copyfile(live,work/'effective.json')
        # Bind the actual editable model before reachable-cell pruning and type sampling.
        anchor='    model = mx.read_model(product / name)'
        change(src/'sec_build.py',anchor,anchor+'''
    state = json.loads((Path(os.environ['PILOT_WORK'])/'effective.json').read_text())
    p = model.Projection
    for key, source in state['cells'].items():
        if key in p.cells:
            if p.cells[key].formula.source != source:
                p.cells[key].formula = source
        else:
            p.new_cells(key,source)
    absent = reachable_cells(p,results_json)[0] - state['cells'].keys()
    if absent:
        raise ValueError(f'missing reachable live Cells {absent}')
    for key,spec in state['refs']['refs'].items():
        value = float.fromhex(spec['value']) if spec['kind']=='float' else spec['value']
        if getattr(p,key)!=value:
            setattr(p,key,value)
    for key, source in state['cells'].items():
        if p.cells[key].formula.source.strip() != source.strip():
            raise ValueError('lost formula '+key)''')
    (work/'pilot/incumbent/_work').symlink_to(work)
    for name in ('venv','src'):
        (work/name).symlink_to(root/'inc'/name)


def execute(root,case,side,action,workers):
    model=manifest.product(case)
    key=controls.PRODUCTS[model][1]
    import p_wide
    wide=p_wide.enabled(side)
    turbo=wide and p_wide.turbo_enabled()
    work=root/'mx2cy'/case/('F-turbo' if turbo else 'F-wide' if wide else side)
    build=work/'build'/key
    env=dict(os.environ,PILOT_WORK=str(work),PILOT_LIFELIB=str(work/'src/lifelib'),
             PATH=str(work/'venv/bin')+':'+os.environ['PATH'])
    command=['bash',work/'pilot/incumbent/run.sh']
    if action in ('build','import-stock'):
        if work.exists():
            work.rename(work.with_name(work.name+'-'+str(time.time_ns())))
        stage(root,case,side,work)
        extra=[]
        if action=='import-stock':
            if side!='H' or case in CONTROL:
                raise ValueError('only unedited controls can reuse a stock build')
            stock=root/'inc'
            for folder in ('pilot-package/models',f'pilot-package/{key}-inputs','pilot/incumbent/src'):
                for path in (stock/folder).rglob('*'):
                    if not path.is_file() or path.suffix=='.pyc' or path.name in ('sec_run.py','myga.py'):
                        continue
                    if controls.digest(path)!=controls.digest(work/path.relative_to(stock)):
                        raise ValueError('stock source drift '+str(path))
            shutil.copytree(stock/'build'/key,build)
        elif wide:
            extra=p_wide.recursive_build(root,case,work,build,env,command+['build',model])
        else:
            controls.invoke(command+['build',model],work/'log',env=env,timeout=5400)
        log=(build/'compile.log').read_text()
        if any(f not in log for f in ('-DMX_NO_ZERO_PAGES','-march=native')) or '-fprofile' in log:
            raise ValueError('check build flags')
        modules=list(build.rglob('*.so'))
        if not list(build.glob('sec_gather*.so')) or list(build.rglob('*.gcda')):
            raise ValueError('missing gather or profiled build')
        for module in modules:
            if b'__gcov' in subprocess.check_output(['nm',module]):
                raise ValueError('instrumented module')
        files=modules+extra+[work/'pilot/incumbent/src'/f for f in ('sec_run.py','myga.py','sec_models.py')]
        if side=='F':
            files.append(work/'effective.json')
        hashes={str(f.relative_to(work)):controls.digest(f) for f in files}
        (work/'identity.json').write_text(json.dumps(hashes,sort_keys=True))
        return
    identity=work/'identity.json'
    artifact=image_digest=controls.digest(identity)
    csv_input=None
    if side=='F' and os.environ.get('POC7_CSV_ROOT'):
        import csv_mx2cy
        csv_input=csv_mx2cy.identity(model)
        command=[work/'venv/bin/python',HERE/'csv_mx2cy.py']
        env['PYTHONPATH']=env['PILOT_LIFELIB']
        artifact=hashlib.sha256((artifact+json.dumps(csv_input,sort_keys=True)).encode()).hexdigest()
    if side=='F':
        origin=root/'screen/P'/case
        for mode in ('cpu','recursive'):
            if (work/'effective.json').read_bytes()!=(origin/mode/'artifacts/effective.json').read_bytes():
                raise ValueError('stale compiled source')
    if action=='timing':
        prior=[json.loads(line) for line in (root/'incumbent.jsonl').read_text().splitlines()]
        verified=[r for r in prior if r['case']==case and r['side']==side and ('wide' in r)==wide
                  and (r.get('wide',{}).get('variant')=='pooled-gather')==turbo and r['timing']['book']=='shipped']
        if not verified or verified[-1]['artifact']!=artifact:
            raise ValueError('missing shipped verification of this build')
    for name,digest in json.loads(identity.read_text()).items():
        if controls.digest(work/name)!=digest:
            raise ValueError('artifact changed '+name)
    gather,=build.glob('sec_gather*.so')
    folder=work/'runs'/str(time.time_ns())
    env.update(P7_GATHER=controls.digest(gather),P7_RECEIPT=str(folder/'passes.json'))
    n=controls.PRODUCTS[model][0]
    shipped=action=='verify'
    book='shipped' if shipped else 'timing'+str(n)
    inputs=work/'pilot-package'/(key+'-inputs')
    stamp=controls.invoke(command+[key,inputs,folder,book,str(workers)],folder,env=env)
    if controls.digest(identity)!=image_digest or any(controls.digest(work/name)!=digest
            for name,digest in json.loads(identity.read_text()).items()):
        raise ValueError('compiled artifact changed during projection')
    passes=json.loads((folder/'passes.json').read_text())
    if len(set(passes['pids']))!=workers or passes['workers']!=workers:
        raise ValueError('worker mismatch')
    import numpy as np
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected=ref['values'][:,:len(json.loads((inputs/'results.json').read_text())['quantities'])]
    output=folder/(key+('_results.bin' if shipped else '_totals.bin'))
    checked=controls.verify_values(output,expected,None if shipped else n)
    if passes['outputs']!=[checked['output_sha256']]*3:
        raise ValueError('unverified output')
    timing=json.loads((folder/f'timing_{key}.json').read_text())
    if timing['n_projection_items']!=(len(expected) if shipped else n):
        raise ValueError('policy count')
    result=dict(passes,stamp=stamp,artifact=artifact,verified_artifact=artifact,
                verified_output=checked['output_sha256'],flags=0,checked=checked,timing=timing,
                case=case,side=side,gather=env['P7_GATHER'])
    if wide:
        result['wide']=json.loads((work/'wide.json').read_text())
    if csv_input is not None:
        if csv_mx2cy.identity(model)!=csv_input:
            raise ValueError('CSV source changed during projection')
        result['csv']=csv_input
        result['timing']['process_s']=stamp['wall_s']
    controls.append(root/'incumbent.jsonl',result)
    print(json.dumps(result))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['setup','build','verify','timing'])
    parser.add_argument('--case',choices=[c for pair in manifest.books.values() for c in pair[:2]])
    parser.add_argument('--side',choices=['H','F'])
    parser.add_argument('--workers',type=int,choices=[1,4,8],default=1)
    args=parser.parse_args()
    root=Path(os.environ['RUN']).resolve()
    if args.action=='setup':
        setup(root)
    elif not args.case or not args.side:
        parser.error('specify --case and --side')
    else:
        execute(root,args.case,args.side,args.action,args.workers)
