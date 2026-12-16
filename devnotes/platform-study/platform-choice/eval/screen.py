"""One row for every frozen case, route and mode, including missing results."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
P5 = HERE.parent / 'native-performance-recovery'
sys.path[:0] = [str(P5 / 'eval'), str(HERE.parent / 'end-to-end-trial/eval')]
import verify
import check
import reference

F = json.loads((HERE / 'freeze.json').read_text())
check.exact_set(F['cases'][:40], (*verify.PUBLIC, *verify.EXTRA, *verify.EXTENSIONS))
DIRS = dict(P='p', C='cs', J='jl')
CORE = ['myga-base', 'myga-transfer', 'M-forward', 'M-reverse', 'M-cycle',
        'amount2-2', 'V-upstream', 'V-start', 'V-invalid', 'U1', 'U2']
NEGATIVE = {'M-cycle', 'V-invalid'}


def snapshot(route):
    files = sorted((HERE / DIRS[route]).glob('*'))
    return {p.name: verify.digest(p) for p in files if p.is_file()}


def read(path):
    return path.read_text(errors='replace') if path.is_file() else ''


def book_path(root, case):
    actual = 'myga-base' if case.startswith('M-') or case=='U1' else case
    return verify.book_path(actual,root/'books',reference)


def inspect(root, route, case, mode, *, book=None, native_key=None):
    w = root / 'screen' / route / case / mode
    row = dict(route=route, case=case, mode=mode, status='missing')
    if not (w / 'status').exists():
        return row
    a = w / 'artifacts'
    row.update(exit=int(read(w / 'status')), artifacts={
        p.name: verify.digest(p) for p in sorted(a.glob('*')) if p.is_file()})
    report = w / 'report'
    logs = read(w / 'stderr.log') + read(w / 'stdout.log')
    row['log_sha256'] = hashlib.sha256(logs.encode()).hexdigest()
    if row['exit']:
        error = next((line for line in logs.splitlines() if '"error":' in line), '')
        detail = json.loads(error)['error'] if error.startswith('{') else logs
        if 'Traceback' in detail:
            detail = detail.strip().splitlines()[-1]
        refused = re.search(r'cycle|negative history|outofrange|month -\d|Cell \w+:|unsupported|boundsError', detail, re.I)
        emitted = report.exists() and any(report.iterdir())
        return dict(row, status='refused' if refused and not emitted else 'failed',
                    reason=detail[:750])
    if case in NEGATIVE:
        return dict(row, status='failed', reason='negative input produced output in quarantine')
    try:
        row.update(check.validate(report, case, gold=root / 'gold'))
        row.pop('checked_s')
        check.require(reference.fingerprint(book or book_path(root,case))==row['input'],'raw input mismatch')
        if route == 'C':
            rows = [json.loads(line) for line in logs.splitlines() if line.startswith('{')]
            key = native_key or ('myga-base' if case.startswith('M-') or case == 'U1' else
                   'amount2-2' if case.startswith('V-') or case == 'U2' else
                   verify.candidate_key(case))
            running, = [r for r in rows if r.get('key') == key and r.get('mode') == mode]
            for field, file in [('source','Source.cs'), ('image','Policy.dll'), ('plan','plan.json')]:
                check.require(running[field].lower() == row['artifacts'][file], field)
            check.require(all(running[k].lower() == v for k,v in row['hashes'].items()), 'report')
            row['running'] = {k: running[k] for k in ('mvid','method','formulas','generated')}
        if route != 'P' and mode == 'cpu':
            row['audit'] = verify.demand_poison(DIRS[route], a, w / 'stdout.log', row, check)
        if route == 'P' and mode == 'cpu':
            status = json.loads(read(a / 'status.json'))
            check.require(status['ok'] and not status['errors']['flags'], 'aggregate flags')
            row['flags_origin'] = 'expanded from aggregate success'
    except Exception as exc:
        row.update(status='failed', reason=str(exc))
    return row


def execute(root, route, case, mode, resume):
    w = root / 'screen' / route / case / mode
    manifest = w / 'verified.json'
    book = book_path(root,case)
    identity = dict(adapter=snapshot(route), base=F['base'], runner=verify.digest(Path(__file__)),
                    book=reference.fingerprint(book), refs=verify.digest(book/'refs.json'),
                    schema=verify.digest(book/'results.json'))
    if route=='C':
        driver = root/'native/cs/driver'
        identity['driver'] = {str(f.relative_to(driver)):verify.digest(f)
                              for f in driver.rglob('*') if f.is_file()}
    if case in ('V-start','V-invalid','V-upstream','U2') and route=='C':
        identity['base_source']=verify.digest(root/'screen/C/amount2-2/recursive/artifacts/Source.cs')
    if resume and manifest.exists():
        saved = json.loads(read(manifest))
        now = inspect(root, route, case, mode)
        if saved == dict(identity, receipt=now) and now['status'] in ('pass','refused'):
            return
    w.parent.mkdir(parents=True, exist_ok=True)
    if w.exists():
        w.rename(tempfile.mkdtemp(dir=root) + '/previous')
    w.mkdir()
    with (w/'stdout.log').open('w') as out, (w/'stderr.log').open('w') as err:
        code = subprocess.call(['bash', str(HERE/DIRS[route]/'run.sh'), case, mode, str(w/'report')],
                               stdout=out, stderr=err, env=dict(os.environ, RUN=str(root)))
    (w/'status').write_text(str(code))
    row = inspect(root, route, case, mode)
    manifest.write_text(json.dumps(dict(identity, receipt=row)))
    print(route, case, mode, row['status'], row.get('reason','')[:120], flush=True)


def collect(root):
    rows = [inspect(root,r,c,m) for r in DIRS for c in F['cases'] for m in F['modes']]
    for left, right in zip(rows[::2],rows[1::2]):
        if left['status'] == right['status'] == 'pass':
            file = dict(P='effective.json', C='Source.cs', J='revision.jl')[left['route']]
            if left['artifacts'][file] != right['artifacts'][file]:
                for item in (left,right):
                    item.update(status='failed',reason='mode source mismatch')
    (root/'runs.jsonl').write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
    for route in DIRS:
        print(route, Counter(r['status'] for r in rows if r['route']==route))
    return rows


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--collect',action='store_true')
    p.add_argument('--route',action='append',choices=DIRS)
    p.add_argument('--mode',action='append',choices=F['modes'])
    p.add_argument('--case',action='append',choices=F['cases'])
    p.add_argument('--resume',action='store_true')
    args=p.parse_args()
    root=args.root.resolve()
    cases=args.case or CORE
    routes=args.route or list(DIRS)
    modes=args.mode or F['modes']
    for group in (routes,cases,modes):
        if len(set(group)) != len(group):
            p.error('duplicate selection')
    if not args.collect:
        supported = {(r['route'],r['case']) for r in verify.rows(HERE/'evidence/runs.jsonl')
                     if r['status']!='missing'}
        for route in routes:
            for case in cases:
                if (route,case) not in supported:
                    print('missing adapter',route,case)
                    continue
                for mode in modes:
                    if route=='C' and (case.startswith('V-') or case=='U2'):
                        execute(root,route,'amount2-2','recursive',True)
                    if case.endswith('-alternate') or case=='new4-3':
                        execute(root,route,verify.candidate_key(case),mode,True)
                    execute(root,route,case,mode,args.resume)
    rows=collect(root)
    sys.exit(2 if any(r['status'] != ('refused' if r['case'] in NEGATIVE else 'pass')
                      for r in rows if r['route'] in routes and r['case'] in cases
                      and r['mode'] in modes) else 0)
