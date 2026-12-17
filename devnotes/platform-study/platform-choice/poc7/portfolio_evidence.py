"""Summarize actual successful portfolio validations, leaving absent paths explicit."""
import json
from pathlib import Path
import sys
import csv

import manifest
import hashlib


def collect(root,dest):
    evidence={}
    files={'P':('loops','incumbent'),'C':('nativebench','prepared','recursive'),
           'J':('jbench','prepared','recursive')}
    for route,names in files.items():
        for name in names:
            path=root/(name+'.jsonl')
            if not path.exists():
                continue
            for line in path.read_text().splitlines():
                row=json.loads(line)
                if row.get('language') and row['language']!=manifest.controls[route][0]:
                    continue
                case=row['case']
                mode=row.get('mode','recursive' if name in ('incumbent','recursive') else 'cpu')
                side=row.get('side','H' if name in ('prepared','recursive') else 'F')
                expected={'myga':110880,'ulsg':102195,'va':371910 if case=='amount2-2' else 338100}
                if row['checked']['values']!=expected[manifest.product(case)]:
                    continue
                if row['checked']['strict_errors'] or not row['artifact']:
                    raise ValueError('invalid report')
                evidence[route,case,mode,side]=row
    raw=dest/'evidence/portfolio.jsonl'
    with raw.open('w') as stream, (dest/'portfolio.csv').open('w',newline='') as table:
        writer=csv.writer(table,lineterminator='\n')
        writer.writerow(['route','case','mode','side','status','fields','values','max_abs_error','artifact','receipt'])
        for spec in manifest.timing:
            if spec['workers']!=1:
                continue
            for side in 'HF':
                key=(spec['route'],spec['case'],spec['mode'],side)
                if key not in evidence:
                    writer.writerow([*key,'missing',spec['fields'],'','','',''])
                    continue
                row=evidence[key]
                record=dict(route=key[0],case=key[1],mode=key[2],side=side,report=row)
                encoded=json.dumps(record,sort_keys=True,allow_nan=False)
                identity=hashlib.sha256(encoded.encode()).hexdigest()
                print(encoded,file=stream)
                writer.writerow([*key,'pass',spec['fields'],row['checked']['values'],row['checked']['max_abs_error'],
                                 row['artifact'],identity])
    print('validated portfolio sides',len(evidence))


if __name__=='__main__':
    collect(*map(Path,sys.argv[1:]))
