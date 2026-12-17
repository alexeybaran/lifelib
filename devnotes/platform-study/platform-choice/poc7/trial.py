"""PoC 7 correctness run and offline report verification."""
import argparse
import fcntl
import csv
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
P6 = HERE.parent
sys.path.insert(0,str(P6/'eval'))
import screen
from truth import EXTRA, book_for
import manifest
import performance
import selection

FREEZE = json.loads((HERE/'freeze.json').read_text())
assert FREEZE['cases'] == manifest.cases
BASE = {'V-guard-year':'base-2','V-current-fee':'current-2',
        'V-elif':'regression-guard-2','V-elif-threshold':'regression-threshold-2'}
REUSE = {'S-alt':'ulsg-base','S-fee-alt':'S-fee','V-guard-year-alt':'V-guard-year',
         'V-current-fee-alt':'V-current-fee','V-elif-threshold-alt':'V-elif-threshold'}


def options(root, case):
    if case in EXTRA:
        key = 'ulsg-base' if case.startswith('S-') else BASE[case.removesuffix('-alt')]
        return book_for(root,case),key
    return screen.book_path(root, case),None


def history_proof(root, mode):
    """Tie an indirect exception to the one changed branch and its emitted worker."""
    base = root/'screen'/'C'
    work = base/'V-invalid'/mode
    artifacts = work/'out'/'artifacts'/mode/'amount2'
    control = screen.inspect(root,'C','amount2-2',mode)
    if control['status'] != 'pass':
        return None
    original = (base/'amount2-2'/mode/'artifacts'/'Source.cs').read_text()
    guard = 'month >= 2 ? FeeByAmount(Premiums(month - 2))'
    edit = guard.replace('>= 2','>= 1')
    if original.count(guard)!=1 or original.replace(guard,edit)!=(artifacts/'Source.cs').read_text():
        return None
    identity = json.loads((artifacts/'identity.json').read_text())
    logs = [json.loads(line) for line in (work/'stdout.log').read_text().splitlines() if line.startswith('{')]
    files = dict(source='Source.cs',image='Policy.dll',plan='plan.json',
                 generated='Generated.cs',formulas='Formulas.cs')
    hashes = {name:screen.verify.digest(artifacts/name) for name in files.values()}
    if any(identity[k].lower()!=hashes[name] for k,name in files.items()):
        return None
    if any(logs[0][k]!=identity[k] for k in ('source','plan','image')):
        return None
    failure = logs[-1]
    if failure['name']!='amount2' or failure['mode']!=mode:
        return None
    error = failure['error']
    if mode=='cpu':
        code = (artifacts/'Generated.cs').read_text()
        read = re.search(r'month >= 1 \? FeeByAmount\(Read(\d+)\(month - 2\)\)',code)
        if (not read or not error.startswith('System.ArgumentOutOfRangeException:') or
                "(Parameter 'month')" not in error or 'Projection.Run(' not in error):
            return None
        slot = read[1]
        plan = json.loads((artifacts/'plan.json').read_text())
        methods = [p['method'] for p in plan['order'] if p['Id']==int(slot)]
        if methods!=['NativeStudy.Models.Projection.Premiums(long)']:
            return None
        check = f'private double Read{slot}(long month)\n{{\n    if (month < 0) throw new ArgumentOutOfRangeException(nameof(month));'
        if check not in code:
            return None
    else:
        if edit not in (artifacts/'Formulas.cs').read_text() or 'by month -' not in error:
            return None
        if not re.search(r'Projection\.ComputePremiums\(Int64 month\)\s+at NativeStudy.Models.Projection\.SparsePremiums\(Int64 month\)\s+at NativeStudy.Models.Projection\.ComputeExpenses\(',error):
            return None
    return dict(artifacts=hashes,control=control['artifacts']['Source.cs'],
                failure=error,reason='negative history at month -1 via Expenses -> Premiums (matched control)')


def julia_history_proof(root,mode):
    """Match the invalid call to a validated control and the worker that ran."""
    import hashlib
    base=root/'screen/J'
    work=base/'V-invalid'/mode
    a=work/'artifacts'
    src=work/'tree/native-performance-recovery/jl'
    control=screen.inspect(root,'J','amount2-2',mode)
    if control['status']!='pass':
        return None
    original=(base/'amount2-2'/mode/'artifacts/revision.jl').read_text()
    guard='t >= 2 ? fee_by_amount(premiums(t - 2))'
    edit=guard.replace('>= 2','>= 1')
    code=(a/'revision.jl').read_text()
    if original.count(guard)!=1 or original.replace(guard,edit).rstrip()!=code.rstrip():
        return None
    planner=b'' if mode=='recursive' else (src/'loop.jl').read_bytes()+(src/'clock.jl').read_bytes()
    pieces=[(P6.parent/'native-study/julia/models/va.jl').read_bytes(),code.encode(),
            (a/'report.jl').read_bytes(),(src/'NativeCells.jl').read_bytes(),(src/'main.jl').read_bytes(),planner]
    identity=hashlib.sha256(b'\0'.join(pieces)).hexdigest()
    if identity!=(a/'artifact.sha256').read_text().strip():
        return None
    error=(work/'stderr.log').read_text()
    line=code[:code.index(edit)].count('\n')+1
    if mode=='recursive':
        if not (re.search(r'the return scenario sets no return for subaccount \d+ by month -[1-9]\d*',error)
                and 'inv_return_mth' in error and re.search(
                    rf'\] premiums\s+@ [^\n]+\s+\[\d+\] macro expansion\s+@ ./revision\.jl:{line} \[inlined\]\s+\[\d+\] var"##expenses#',error)):
            return None
    elif not re.search(r'(unscheduled|uninitialized) month -1 in premiums\b',error):
        return None
    return dict(control=control['artifacts']['revision.jl'],failure=error,
                reason='negative history at month -1 via expenses -> premiums (matched control)')


def inspect(root, route, case, mode):
    book,key = options(root,case)
    row = screen.inspect(root,route,case,mode,book=book,native_key=key)
    if row['status']=='pass' and route=='J' and case in REUSE:
        try:
            proof = screen.check.validate(root/'screen'/route/case/mode/'baseline',REUSE[case],gold=root/'gold')
            row['baseline_hashes'] = proof['hashes']
        except Exception as error:
            row.update(status='failed', reason=f'baseline replay: {error}')
    if row['status']=='refused' and route in ('C','J') and case=='V-invalid':
        try:
            proof = (history_proof if route=="C" else julia_history_proof)(root,mode)
        except (OSError,ValueError,KeyError,IndexError):
            proof = None
        if not proof:
            row['status']='failed'
        else:
            row.update(proof)
    if row['status']=='refused':
        detail = row['reason'].lower()
        expected = {'M-cycle':('cycle',),'V-invalid':('negative history','month -1','index -1')}
        if not any(pattern in detail for pattern in expected.get(case,())):
            row['status']='failed'
    if row['status']=='pass' and manifest.product(case)=='ulsg':
        with np.load(root/'gold'/(case+'.npz')) as ref:
            values = ref['values']
        columns = json.loads((book/'results.json').read_text())['quantities']
        path = root/'screen'/route/case/mode/'report/values.bin'
        actual = np.fromfile(path,'<f8').reshape(values.shape)
        for label in ('status','grace_mth','is_guar_active'):
            j = columns.index(label)
            if not np.array_equal(actual[:,j], values[:,j]):
                row.update(status='failed', reason=f'inexact {label}')
    return row


def execute(root, route, case, mode, resume):
    # Keep report, logs and receipt together while replacing the work tree.
    directory=root/'screen'/route/case
    directory.mkdir(parents=True,exist_ok=True)
    with (directory/(mode+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return _execute(root,route,case,mode,resume)


def _execute(root, route, case, mode, resume):
    work = root/'screen'/route/case/mode
    book,key = options(root,case)
    env = dict(os.environ,RUN=str(root),POC7_REPORT_MODE=mode)
    for name in ('P7_BOOK','P7_REUSE','P6_BASELINE','P6_RELEASE','POC5_JULIA_EDIT'):
        env.pop(name,None)
    if case in EXTRA or case.endswith('-alternate') or case in ('new4-3','distinct-new1-3'):
        env['P7_BOOK']=str(book)
    if case in REUSE:
        env['P7_REUSE']=REUSE[case]
    identity = dict(commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                    inputs=screen.reference.fingerprint(book), adapter=screen.snapshot(route))
    identity['options']={k:env.get(k) for k in ('POC7_HANDOVER','CS_HANDOVER','CS_SCHEDULE','CS_CACHE',
                                            'POC7_COMPACT','POC7_PILOT_SPACE','CS_HANDOVER_HOT','CS_INLINE_SAFE','POC7_FULL_MEMO','CS_WIDE','POC7_WIDE','CS_TURBO','POC7_TURBO','CS_VA22','POC7_VA22','CS_PARTITION','CS_PREFIX','CS_FAST','POC7_FLUSH','POC7_INTERIOR','POC7_RANGE','POC7_DENSE','CS_MEMO_ROWS')}
    if route=='C':
        driver=root/'native/cs/driver'
        identity['staging']={name:screen.verify.digest(HERE/name)
                             for name in ('stage_native_cs.sh','NativeEdits.cs','freeze.json')}
        identity['driver']={name:screen.verify.digest(driver/name)
                            for name in ('bin/Trial.dll','inputs.sha256','source.sha256')}
    if route=='J':
        identity['staging']={name:screen.verify.digest(HERE/name)
                             for name in ('stage_native.jl','pilot_space.jl','canonical.jl','j_experiment_sum.jl','freeze.json')}
    clean = not subprocess.check_output(['git','status','--porcelain','--',':(top)devnotes/platform-study'])
    previous = work/'receipt.json'
    if resume and clean and previous.exists():
        saved = json.loads(previous.read_text())
        if saved['identity']==identity and saved['row']==inspect(root,route,case,mode) and saved['row']['status'] in ('pass','refused'):
            return
    if work.exists():
        work.rename(Path(tempfile.mkdtemp(dir=root))/'previous')
    work.mkdir(parents=True)
    with (work/'stdout.log').open('w') as out, (work/'stderr.log').open('w') as err:
        code = subprocess.call(['bash',str(P6/screen.DIRS[route]/'run.sh'),case,mode,str(work/'report')],
                               env=env,stdout=out,stderr=err)
    (work/'status').write_text(str(code))
    row = inspect(root,route,case,mode)
    attempt = dict(identity=identity,row=row)
    if clean:
        previous.write_text(json.dumps(attempt))
    with (root/'attempts.jsonl').open('a') as f:
        print(json.dumps(attempt),file=f)
    print(route,case,mode,row['status'],row.get('reason','')[:140],flush=True)


def collect(root):
    rows = [inspect(root,x['route'],x['case'],x['mode']) for x in manifest.checks]
    for a,b in zip(rows[::2],rows[1::2]):
        if a['status']==b['status']=='pass':
            file = dict(P='effective.json',C='Source.cs',J='revision.jl')[a['route']]
            if not a['artifacts'].get(file) or a['artifacts'][file]!=b['artifacts'].get(file):
                for row in (a,b):
                    row.update(status='failed',reason='mode source mismatch')
    return rows


def write_csv(path,rows):
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def report(dest,rows):
    coverage=[]
    for spec,row in zip(manifest.checks,rows,strict=True):
        if any(spec[k]!=row[k] for k in ('route','case','mode')):
            raise ValueError('incorrect or duplicate slot')
        coverage.append(dict(spec,status=row['status'],reason=row.get('reason','').partition('\n')[0]))
    write_csv(dest/'coverage.csv',coverage)
    builds = []
    for row in rows:
        if row['status']=='missing':
            continue
        artifacts = row.get('artifacts',{})
        source,binary = {'P':('effective.json','pilot'),'J':('revision.jl','report.jl'),
                         'C':('Source.cs','Policy.dll')}[row['route']]
        builds.append(dict(route=row['route'],case=row['case'],mode=row['mode'],
                           status=row['status'],source_sha256=artifacts.get(source,''),
                           worker_sha256=artifacts.get(binary,''),engine='unknown',qualified=False))
    if builds:
        write_csv(dest/'builds.csv',builds)
    receipts = dest/'confirmation.jsonl'
    pairs = [json.loads(line) for line in receipts.read_text().splitlines()] if receipts.exists() else []
    bench=performance.results(manifest.timing,pairs)
    write_csv(dest/'bench.csv',bench)
    packets=selection.reviewed_packets(dest)
    scores,scenarios=selection.decisions(coverage,bench,pairs,packets)
    write_csv(dest/'score.csv',[dict(route=r,score=scenarios.get('Default',{}).get(r,''),
              reason='eligible' if r in scores else 'G1-G4 incomplete') for r in manifest.routes])
    write_csv(dest/'sensitivity.csv',[dict(scenario=k,route=r,score=scenarios.get(k,{}).get(r,''),
              status='eligible' if r in scores else 'blocked')
              for k in FREEZE['weights'] for r in manifest.routes])
    if scores:
        for build in builds:
            if build['route'] in scores:
                build.update(qualified=True,engine=packets[build['route']]['E'])
        write_csv(dest/'builds.csv',builds)
    for route in manifest.routes:
        print(route,manifest.Counter(x['status'] for x in coverage if x['route']==route))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['verify','collect','score'])
    parser.add_argument('root',type=Path)
    for name in ('route','case','product','mode'):
        parser.add_argument('--'+name,action='append',choices=sorted({x[name] for x in manifest.checks}))
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    root=args.root.resolve()
    root.mkdir(exist_ok=True,parents=True)
    if args.stage=='score':
        report(root,[json.loads(line) for line in (root/'runs.jsonl').read_text().splitlines()])
        sys.exit(0 if all(r['status']=='eligible' for r in csv.DictReader((root/'sensitivity.csv').open())) else 2)
    if args.stage=='verify':
        done=set()
        def visit(route,case,mode):
            if (route,case,mode) in done:
                return
            if case in REUSE:
                visit(route,REUSE[case],mode)
            if case.endswith('-alternate') or case=='new4-3':
                visit(route,screen.verify.candidate_key(case),mode)
            if route=='C':
                if case in EXTRA:
                    visit(route,options(root,case)[1],mode)
                elif case.startswith('V-') or case=='U2':
                    visit(route,'amount2-2','recursive')
                    if case=='V-invalid':
                        visit(route,'amount2-2',mode)
            execute(root,route,case,mode,args.resume)
            done.add((route,case,mode))
        for x in manifest.checks:
            if all(not getattr(args,k) or x[k] in getattr(args,k) for k in ('route','case','product','mode')):
                visit(x['route'],x['case'],x['mode'])
        if not done:
            parser.error('empty selection')
    rows=collect(root)
    (root/'runs.jsonl').write_text(''.join(json.dumps(x,sort_keys=True)+'\n' for x in rows))
    report(root,rows)
    sys.exit(2 if any(x['status']!=('refused' if x['case'] in screen.NEGATIVE else 'pass')
                      for x in rows if args.stage=='collect' or (x['route'],x['case'],x['mode']) in done) else 0)
