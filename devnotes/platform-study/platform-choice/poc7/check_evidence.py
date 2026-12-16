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


if __name__=='__main__':
    check()
