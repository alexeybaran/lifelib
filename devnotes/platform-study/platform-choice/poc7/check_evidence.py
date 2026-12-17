"""Recompute the development claims from saved receipts without native binaries."""
import csv
import json
from pathlib import Path
import tempfile

import trial

HERE=Path(__file__).resolve().parent
RAW=HERE/'evidence'


def require(test, detail):
    if not test:
        raise ValueError(detail)


def check():
    for flags in ('preview','release'):
        for phase in ('before','after'):
            cases=json.loads((RAW/f'{phase}-{flags}.json').read_text())['cases']
            require([item['case'] for item in cases]==['control','guard','current'],'probe order')
            reports=[item['books'][name] for item in cases for name in ('shipped','alternate')]
            require(all(r['worker_ok'] and r['ledger_agrees'] and not r['flags'] for r in reports),'status')
            expected=[0,0,0,16,332,340] if phase=='before' else [0]*6
            require([r['mismatches'] for r in reports]==expected,'regression count')
    reports=[json.loads(line) for line in (RAW/'runs.jsonl').read_text().splitlines()]
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)
        trial.report(root,reports)
        for name in ('coverage','bench','builds','score','sensitivity'):
            file=name+'.csv'
            require((root/file).read_bytes()==(HERE/file).read_bytes(),file)
    references = [json.loads(line) for line in (RAW/'references.jsonl').read_text().splitlines()]
    require([x['case'] for x in references]==[case for case in trial.manifest.cases
            if case not in trial.screen.NEGATIVE], 'reference inventory')
    reference={x['case']:x for x in references}
    slots={}
    for spec,row in zip(trial.manifest.checks,reports,strict=True):
        slots[row['route'],row['case'],row['mode']]=row
        if row['status']=='pass':
            require(spec['expected']=='pass','invalid successful case')
            expected=reference[row['case']]
            require(row['oracle']==expected['oracle'] and row['input']==expected['inputs'],spec)
            for name in ('ids','discrete','flags'):
                require(row['hashes'][name]==expected['digests'][name],spec)
            n,values,discrete={'myga':(14,110880,76230),'va':(23,371910,371910),
                               'ulsg':(9,102195,95382)}[spec['product']]
            require((row['ids'],row['values'],row['discrete'])==(n,values,discrete),spec)
            require(row['flags']==n and row.get('consumer_errors',0)==0,spec)
            require(set(row['hashes'])=={'ids','discrete','flags','values'},spec)
        if row['status']=='refused':
            require(spec['expected']=='reject' and row['exit']!=0,spec)
            reason=row['reason'].lower()
            if row['case']=='M-cycle':
                require('cycle' in reason,spec)
            else:
                require(any(k in reason for k in ('negative history','month -1','index -1')),spec)
                if row['route']=='J':
                    control=slots['J','amount2-2',row['mode']]
                    require(control['status']=='pass' and row['control']==control['artifacts']['revision.jl'],spec)
                    marker='inv_return_mth' if row['mode']=='recursive' else 'month -1 in premiums'
                    require(marker in row['failure'] and 'artifact.sha256' in row['artifacts'],spec)
                if row['route']=='C':
                    control=slots['C','amount2-2',row['mode']]
                    require(control['status']=='pass' and row['control']==control['artifacts']['Source.cs'],spec)
                    marker='Projection.ComputePremiums(' if row['mode']=='recursive' else "Parameter 'month'"
                    require(marker in row['failure'] and 'Policy.dll' in row['artifacts'],spec)
    for route,file in (('P','pilot'),('C','Policy.dll')):
        for case,base in trial.REUSE.items():
            a,b=(slots[route,key,'cpu'] for key in (case,base))
            if a['status']=='pass':
                require(b['status']=='pass' and a['artifacts'][file]==b['artifacts'][file],case)
    for line in (RAW/'jit.jsonl').read_text().splitlines():
        jit=json.loads(line)
        receipt=slots['C',jit['case'],'cpu']
        require(jit['image'].lower()==receipt['artifacts']['Policy.dll'],'JIT image')
        require(jit['report']['hashes']==receipt['hashes'],'JIT report')
    with (HERE/'bench.csv').open() as stream:
        require(all(r['status']=='unresolved' for r in csv.DictReader(stream)),'unverified speed')


def portfolio():
    import hashlib
    with (HERE/'portfolio.csv').open() as f:
        rows=list(csv.DictReader(f))
    expected=[(s,side) for s in trial.manifest.timing if s['workers']==1 for side in 'HF']
    raw={hashlib.sha256(line.encode()).hexdigest():json.loads(line)
         for line in (RAW/'portfolio.jsonl').read_text().splitlines()}
    for row,(spec,side) in zip(rows,expected,strict=True):
        require(row['side']==side and all(row[k]==str(spec[k]) for k in ('route','case','mode','fields')),spec)
        if row['status']=='missing':
            require(not row['receipt'] and not row['artifact'],spec)
            continue
        record=raw.pop(row['receipt'])
        require(row['status']=='pass' and all(record[k]==row[k] for k in ('route','case','mode','side')),row)
        report=record['report']
        checks=report['checked']
        points,months={'myga':(14,495),'va':(23,735),'ulsg':(9,757)}[spec['product']]
        require(int(row['values'])==checks['values']==points*months*spec['fields'],spec)
        require(not checks['strict_errors'] and checks['max_abs_error']==float(row['max_abs_error']),spec)
        require(report['artifact']==row['artifact'] and len(row['artifact'])==64,spec)
        if 'runs_s' in report:
            trial.performance.passes(report)
    require(not raw,'unmatched portfolio receipts')


def adjacent():
    cases={(r,m) for r in 'PCJ' for m in trial.manifest.modes}
    hashes=set()
    for line in (RAW/'adjacent.jsonl').read_text().splitlines():
        record=json.loads(line)
        cases.remove((record['route'],record['mode']))
        report=record['report']
        require(record['first_ids']==[2**53,2**53+1],'adjacent integers')
        require(report['status']=='pass' and len(record['artifact'])==64,'identity')
        require((report['ids'],report['values'],report['discrete'],report['flags'])==
                (9,102195,95382,9),'changed book shape')
        hashes.add((report['input'],report['hashes']['ids'],report['hashes']['discrete'],report['hashes']['flags']))
    require(not cases and len(hashes)==1,'inconsistent changed books')


def diagnostics():
    keys={(r,m,s) for r in 'PCJ' for m in trial.manifest.modes for s in 'HF'}
    pairs={}
    for line in (RAW/'smoke7.jsonl').read_text().splitlines():
        record=json.loads(line)
        key=record['route'],record['mode'],record['side']
        keys.remove(key)
        require(record['qualified'] is False and record['case']=='myga-base',key)
        spec=next(s for s in trial.manifest.timing if all(s[k]==record[k]
                  for k in ('route','mode','case','workers')))
        require(all(record[k]==v for k,v in spec.items()),key)
        require(pairs.setdefault(key[:2],record['workers'])==record['workers'],key)
        trial.performance.passes(record['result'])
    require(not keys,'missing diagnostic')


def key_trials():
    import performance
    import hashlib
    before,after=[json.loads(line) for line in (RAW/'j-key-probes.jsonl').read_text().splitlines()]
    checked,small,large=[json.loads(line) for line in (RAW/'j-key-validation.jsonl').read_text().splitlines()]
    require(before['artifact']!=after['artifact']==checked['artifact']==large['artifact'],'worker change')
    require(before['result']['verified_output']==after['result']['verified_output'],'probe parity')
    require(small==after['result'] and checked['checked']['values']==338100,'checked worker')
    for probe in (before,after):
        require((probe['policies'],probe['workers'],probe['qualified'])==(46,1,False),'probe scope')
        require(probe['artifact']==probe['result']['artifact'],'probe image')
    for record,n in [(before['result'],46),(small,46),(large,6647)]:
        performance.passes(record)
        require(record['worker']['policies']==n and record['worker']['columns']==20,'VA workload')
        require(record['checked']['values']==14700 and not record['checked']['strict_errors'],'VA totals')
    audit=json.loads((HERE/'independent.json').read_text())
    for name in ('screen-pairs.jsonl','timing-attempts.jsonl'):
        digest=hashlib.sha256((RAW/'screen'/name).read_bytes()).hexdigest()
        key='pairs_sha256' if name=='screen-pairs.jsonl' else 'attempts_sha256'
        require(digest==audit['development'][key],'timing evidence changed')


if __name__=='__main__':
    check()
    portfolio()
    adjacent()
    diagnostics()
    key_trials()
    import migration_report
    require(migration_report.report()==(HERE/'TRANSFER.md').read_text(),'native diagnostics')
