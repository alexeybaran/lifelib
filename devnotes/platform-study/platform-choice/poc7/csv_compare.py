"""One external source-CSV diagnostic pair, never a campaign or confirmation row.

From poc7 with the campaign environment (including RUN and KIT) and runtime.sh:
  python csv_compare.py check C myga-transfer cpu 1
  python csv_compare.py run C myga-transfer cpu 1 --order FH

The original controls keep their historical inputs. Native CLI wall time includes
staging and startup. Worker passes exclude source ingestion. P CPU uses the checked turbo tree
with CSV loading, preserving the 20-column benchmark width for VA base.
"""
import argparse
import ast
import contextlib
import fcntl
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

import numpy as np

import campaign
import csv_audit
import csv_cpp
import incumbent
import loops
import manifest
import performance
from incumbent import controls

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text())


def select(route, case, mode, workers):
    rows = [r for r in manifest.timing if (r['route'],r['case'],r['mode'],r['workers']) ==
            (route,case,mode,workers)]
    if len(rows) != 1:
        raise ValueError('unsupported comparison')
    return rows[0]


def check_manifest(path, products):
    for line in path.read_text().splitlines():
        digest, file = line.split('  ', 1)
        if controls.digest(products / file) != digest:
            raise ValueError('changed CSV input ' + file)


def stock_identity(root, case):
    """Compare the original worker and the editable conversion before timing."""
    def identify(side):
        folder = root/'mx2cy'/case/side
        gather, = (folder/'build').glob('*/sec_gather.pyx')
        model, = gather.parent.glob('*_US_SEC_nomx_cy/_mx_classes.py')
        tree = ast.parse(model.read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.ClassDef,ast.FunctionDef,ast.Module)) and ast.get_docstring(node) is not None:
                node.body.pop(0)
        import hashlib
        driver = folder/'pilot/incumbent/src'
        return dict(gather=controls.digest(gather), runner=controls.digest(driver/'sec_run.py'),
                    driver=controls.digest(driver/'myga.py'), models=controls.digest(driver/'sec_models.py'),
                    layout=controls.digest(model.with_suffix('.pxd')), source=controls.digest(model),
                    executable_ast=hashlib.sha256(ast.dump(tree).encode()).hexdigest())
    h,f = identify('H'),identify('F')
    if any(h[k]!=f[k] for k in ('gather','runner','driver','models')):
        raise ValueError('stock driver or generated gather mismatch')
    return dict(H=h,F=f)


def preflight(root, reports, products, spec, replay=False):
    route, case, mode, model = (spec[k] for k in ('route','case','mode','product'))
    compiled = route == 'P' and mode == 'recursive'
    proof = csv_audit.inspect(reports, root/'gold', products, 'P-compiled' if compiled else route, case, mode)
    base = reports / f'{route}-{case}-{mode}'
    if route == 'C':
        record = read(base/'receipt.json')
        if record['mode'] != mode or any(record[k].lower() != controls.digest(base/(k+'.bin'))
                                         for k in ('ids','values','flags','discrete')):
            raise ValueError('invalid native C# verification')
        check_manifest(base/'csv.sha256', products)
        artifact = record['image'].lower()
        folder = reports/('native-cs-pilot' if replay else 'native-cs')/case/mode/'artifacts'/mode
        if not any((p.parent/'verified.sha256').is_file() and controls.digest(p)==artifact
                   for p in folder.glob('*/Policy.dll')):
            raise ValueError('missing verified C# image')
    elif route == 'J':
        folder = reports/'julia'/case/mode/'verify-bench/artifacts'
        check_manifest(folder/'csv.sha256', products)
        artifact = (folder/'artifact.sha256').read_text().strip()
        proof['inputs'] = controls.digest(folder/'inputs.sha256')
    elif compiled:
        verified = read(reports/f'compiled-{case}.log')
        performance.passes(verified)
        stock = os.getenv('POC7_STOCK_GATHER')=='1'
        if stock != ('wide' not in verified):
            raise ValueError('wrong stock gather profile')
        if stock:
            proof['stock'] = stock_identity(root,case)
        if bool(verified.get('wide',{}).get('inline_gather')) != (os.getenv('POC7_INLINE_GATHER')=='1'):
            raise ValueError('wrong compiled gather profile')
        artifact = verified['artifact']
    else:
        folder = root/'turbo-handover/portfolio'/case/'cpp/F-wide-csv'
        verified = read(folder/'validated.json')
        performance.passes(verified)
        artifact = controls.digest(folder/'cpp/build'/model/'f64/bin/pilot')
        if (artifact != verified['artifact'] or verified['csv']['inputs'] != csv_cpp.snapshot(model)
                or verified['worker']['input_format'] != 'csv' or verified['case'] != case
                or verified['checked']['values'] != shipped_size(root,spec)):
            raise ValueError('stale CSV portfolio worker')
        proof['portfolio'] = verified['checked']
    if proof['checked']['values'] != shipped_size(root, spec):
        raise ValueError('wrong shipped dimensions')
    if compiled:
        control = root/'mx2cy'/case/'H/identity.json'
        proof['control'] = controls.digest(control)
    else:
        control = root/'portfolio'/case/spec['control']/('H' if route=='P' else mode)/'validated.json'
        proof['control'] = read(control)['artifact']
    return dict(proof, artifact=artifact)


def shipped_size(root, spec):
    with np.load(root/'gold'/(spec['case']+'.npz')) as ref:
        count, _, months = ref['values'].shape
        return count * spec['fields'] * months


def native_result(spec, worker, verified, checked):
    n,w,cols = spec['policies'], spec['workers'], spec['fields']
    if spec['route']=='C':
        shape = worker['n'],worker['threads'],worker['columns']
        image,output = worker['image'].lower(),worker['output'].lower()
        if spec['mode']=='cpu':
            counters = worker['handover']
            if len(counters)!=w or any(c['fallbacks'] for c in counters) or sum(c['runs'] for c in counters)!=4*n:
                raise ValueError('incomplete C# schedule')
    else:
        shape = worker['policies'],worker['workers'],worker['columns']
        image,output = worker['artifact_sha256'],worker['output_sha256']
    if shape != (n,w,cols):
        raise ValueError('wrong worker dimensions')
    row = dict(runs_s=worker['runs_s'], outputs=[output]*3, verified_output=checked['output_sha256'],
               artifact=image, verified_artifact=verified, flags=worker['flags'], worker=worker, checked=checked)
    performance.passes(row)
    return row


def candidate(root, reports, products, spec, proof, work):
    route,case,mode,w,n = (spec[k] for k in ('route','case','mode','workers','policies'))
    env = dict(os.environ, RUN=str(reports), POC7_CSV_ROOT=str(products))
    if route=='P':
        stock = os.getenv('POC7_STOCK_GATHER')=='1'
        turbo = root if stock else root/('inline-gather' if os.getenv('POC7_INLINE_GATHER')=='1' else 'turbo-handover')
        with patch.dict(os.environ, RUN=str(turbo), POC7_WIDE=str(int(not stock)), POC7_TURBO=str(int(not stock))), \
                (work/'candidate.log').open('w') as log, contextlib.redirect_stdout(log):
            if mode=='recursive':
                result = incumbent.execute(turbo, case, 'F', 'timing', w)
                if result['timing']['n_projection_items'] != n:
                    raise ValueError('compiled dimensions changed')
            else:
                result = loops.run(turbo, case, 'F', w, n)
        if result['artifact'] != proof['artifact']:
            raise ValueError('portfolio artifact changed')
        performance.passes(result)
        return result
    with np.load(root/'gold'/(case+'.npz')) as ref:
        expected = ref['values'][:,:spec['fields']]
    output = work/'totals.bin'
    replay = os.environ.get('POC7_REPLAY') == '1'
    cmd = ['bash', HERE/'replay.sh','standalone',route,'timing',case,mode,str(w),str(n),output]
    stamp = controls.invoke(cmd,work,env=env)
    worker = controls.last_json(work/'stdout.log')
    if replay:
        if worker.get('driver') != 'pilot-replay':
            raise ValueError('missing native replay driver')
        if route == 'J' and (worker['recoveries'] or (mode=='recursive' and worker['items_created'] != n)):
            raise ValueError('unexpected replay fallback or allocation count')
    checked = controls.verify_values(output,expected,n)
    return dict(native_result(spec,worker,proof['artifact'],checked),stamp=stamp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('check','run'))
    parser.add_argument('route',choices=manifest.routes)
    parser.add_argument('case',choices=csv_audit.CASES)
    parser.add_argument('mode',choices=manifest.modes)
    parser.add_argument('workers',type=int,choices=(1,4,8))
    parser.add_argument('--julia-profile',choices=('dense','handover','unary'))
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument('--replay-native',action='store_true')
    profiles.add_argument('--inline-gather',action='store_true')
    profiles.add_argument('--stock-gather',action='store_true')
    parser.add_argument('--reports',type=Path)
    parser.add_argument('--order',choices=('HF','FH'),default='HF')
    args = parser.parse_args()
    root = Path(os.environ['RUN']).resolve()
    products = Path(os.getenv('POC7_CSV_ROOT', HERE.parents[3]/'lifelib/libraries/uslib/products')).resolve()
    reports = (args.reports or root/'csv-reports').resolve()
    spec = select(args.route,args.case,args.mode,args.workers)
    for k in list(os.environ):
        if k.startswith(('POC7_','CS_','PILOT_','P7_','POC5_JULIA_')):
            os.environ.pop(k)
    os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')
    if args.julia_profile and args.route!='J':
        parser.error('--julia-profile requires J')
    row = dict(spec,phase='external-csv-diagnostic',confirmation=False,order=args.order,host=campaign.capacity())
    if args.stock_gather:
        if (args.route,args.mode)!=('P','recursive'):
            parser.error('--stock-gather requires recursive P')
        row['profile']='stock-gather'
        os.environ['POC7_STOCK_GATHER']='1'
    if args.inline_gather:
        if (args.route,args.mode)!=('P','recursive'):
            parser.error('--inline-gather requires recursive P')
        row['profile']='inline-gather'
        os.environ['POC7_INLINE_GATHER']='1'
    if args.replay_native:
        if args.route not in ('C','J') or args.julia_profile:
            parser.error('--replay-native requires C or J without a Julia experiment')
        row['profile']='pilot-replay'
    elif args.route=='J':
        row['profile'] = os.environ['POC7_JULIA_PROFILE'] = args.julia_profile or 'dense'
    with patch.dict(os.environ,POC7_CSV_ROOT=str(products)):
        proof = preflight(root,reports,products,spec,args.replay_native)
    if args.action=='check':
        print(json.dumps(dict(row,proof=proof)))
        return
    if args.workers>row['host']['available']:
        raise ValueError('insufficient CPU capacity')
    work = Path(tempfile.mkdtemp(prefix='diagnostic.',dir=reports))
    row.update(proof=proof,work=str(work))
    try:
        for side in args.order:
            if side=='H':
                with (work/'control.log').open('w') as log, contextlib.redirect_stdout(log):
                    row['H'] = campaign.dispatch(root,spec,'H')
                performance.passes(row['H'])
                if row['H']['artifact']!=proof['control']:
                    raise ValueError('control changed')
            else:
                with patch.dict(os.environ,POC7_CSV_ROOT=str(products),POC7_REPLAY=str(int(args.replay_native))):
                    row['F'] = candidate(root,reports,products,spec,proof,work)
                    if preflight(root,reports,products,spec,args.replay_native)!=proof:
                        raise ValueError('verification changed during projection')
        h,f = (np.array(row[s]['runs_s']) for s in 'HF')
        if f.shape!=(3,) or not np.isfinite(f).all() or min(f)<=0:
            raise ValueError('invalid candidate times')
        row['ratio_h_over_f'] = dict(first=h[0]/f[0],median=np.median(h)/np.median(f),best=min(h)/min(f))
        controls.append(reports/'diagnostics.jsonl',row)
        print(json.dumps(row))
    except Exception as exc:
        controls.append(reports/'diagnostic-errors.jsonl',dict(row,error=str(exc)))
        raise


if __name__=='__main__':
    with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        main()
