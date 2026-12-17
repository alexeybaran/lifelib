"""Offline cross-check of independently generated direct CSV loop reports."""
import json
from pathlib import Path
import re
import sys

import csv_audit
from pilot_evidence import HERE, proof, read
from schedule_audit import compare


def validate(row, expected):
    if row['columns'] != expected:
        raise ValueError('wrong report columns')
    reference = row['P']
    for route in 'PCJ':
        plan = row[route]
        if plan['outputs'] != reference['outputs'] or len(plan['outputs']) != len(expected):
            raise ValueError(f'{route} output delay mismatch')
        if plan['drain'] != max(reference['outputs']):
            raise ValueError(f'{route} unexpected drain')
        if plan['checked']['strict_errors'] or plan['checked']['values'] != reference['checked']['values']:
            raise ValueError(f'{route} report mismatch')
        if not plan['count'] or plan['count'] != sum(plan['delay_counts'].values()):
            raise ValueError(f'{route} incomplete phase inventory')


def collect(root, folders, case):
    p,c,j = folders
    product = ('myga','va','ulsg')[csv_audit.CASES.index(case)//2]
    columns = read(root/'gold'/(case+'.json'))['columns']
    width = 20 if case=='base-2' else len(columns)
    products = HERE.parents[3]/'lifelib/libraries/uslib/products'
    reports = {'P':csv_audit.inspect(p,root/'gold',products,'P',case,'cpu'),
               'C':proof(root,c,'C',case,'cpu'), 'J':proof(root,j,'J',case,'cpu')}
    record = read(p/f'P-{case}-cpu.log')
    artifact = Path(record['artifacts'])
    if record['case']!=case or Path(record['report']).resolve()!=(p/f'P-{case}-cpu').resolve():
        raise ValueError('wrong Python verification')
    schedule = artifact/(product+'.json')
    for file in (schedule,artifact/'pilot',artifact/'model.h'):
        if csv_audit.digest(file)!=read(artifact/'identity.json')[file.name]:
            raise ValueError(f'changed artifact {file.name}')
    reports['P'].update(artifact=csv_audit.digest(artifact/'pilot'),generated=csv_audit.digest(artifact/'model.h'))
    cs, = [f.parent/'plan.json' for f in (c/'native-cs-pilot'/case/'cpu/artifacts/cpu').glob('*/verified.sha256')]
    jl = j/'julia'/case/'cpu/verify-bench/artifacts/report.jl'
    row = compare(schedule,cs,jl,width=width,diagnostics=columns[width:])
    receipt = read(c/f'C-{case}-cpu/receipt.json')
    if row['C']['sha256']!=receipt['plan'].lower():
        raise ValueError('changed C# plan')
    row['C']['fallbacks'] = receipt['handover']['fallbacks']
    status = json.loads((j/f'J-{case}-cpu.log').read_text().splitlines()[0])
    if status['artifact_sha256'] != reports['J']['artifact']:
        raise ValueError('changed Julia artifact')
    row['P']['drain'] = int(re.search(r'#define PILOT_DMAX (\d+)',(artifact/'model.h').read_text())[1])
    row['C']['drain'] = reports['C']['schedule']['drain']
    row['J']['drain'] = int(re.search(r'const DIRECT_FLUSH = (\d+)',jl.read_text())[1])
    for route,report in reports.items():
        plan = row[route]
        if plan['count'] != report.get('phases',plan['count']):
            raise ValueError('incomplete schedule')
        del plan['instances']
        plan.update({key:report[key] for key in ('checked','artifact','generated','trace_sha256')})
        plan['csv'] = sorted(report['csv'])
        for name,digest in report['csv'].items():
            if row.setdefault('inputs',{}).setdefault(name,digest)!=digest:
                raise ValueError('inconsistent input '+name)
    validate(row,columns[:width])
    return row


if __name__=='__main__':
    root,p,c,j = map(Path,sys.argv[1:])
    data = {case:collect(root,(p,c,j),case) for case in csv_audit.CASES}
    print(json.dumps(data,indent=2,sort_keys=True))
