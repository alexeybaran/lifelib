"""Reconcile reuse worker receipts and inspect their emitted benchmark loops."""
import argparse
import json
import os
from pathlib import Path
import re

import wide_proofs as proof


def capture(root,spec):
    row=proof.capture(root,spec)
    folder=root/'portfolio'/spec['case']/spec['route']/'cpu'
    if spec['route']=='C':
        source,=(folder/'artifacts/cpu').glob('*/Generated.cs')
        text=source.read_text()
        row['validated_scan']='Math.Min(first + 12, activeHorizon)' in text
        row['key_helpers']=sorted(set(re.findall(r'private \w+ ByKey_(\w+)\(long key\)',text)))
    else:
        text=next((folder/'runs').glob('*/artifacts/report.jl')).read_text()
        for name in ('GUARDED_INPUTS','VALIDATED_KEY_LISTS'):
            row[name]=int(re.search('const '+name+r' = (\d+)',text)[1])
    return row


def verify(rows):
    specs={r['route']:r for r in proof.manifest.timing if r['case']=='base-2' and
           r['route'] in 'CJ' and r['mode']=='cpu' and r['workers']==1}
    for row in rows:
        spec=specs.pop(row['route'])
        if any(row[k]!=v for k,v in spec.items()):
            raise ValueError('wrong VA comparison')
        width=row['validation']
        original=proof.check_width(spec,width)
        full=row['full']
        if full['status']!='pass' or any(full[k]!=original[k] for k in ('oracle','input','ids','discrete','flags','values')):
            raise ValueError('invalid primary report')
        field='Source.cs' if row['route']=='C' else 'revision.jl'
        if row['source']!=original['artifacts'][field] or row['source']!=full['artifacts'][field]:
            raise ValueError('wrong source')
        if row['route']=='C':
            counts=width['worker']['handover']
            if (not row['validated_scan'] or 'SubaccountId' not in row['key_helpers']
                    or counts['fallbacks'] or counts['runs']!=full['ids']
                    or width['worker']['image'].lower()!=width['artifact'] or width['source']!=row['source']):
                raise ValueError('invalid scheduled C# worker')
        elif (full['audit']['demand_cell_methods'] or not row['wide'] or
              row['GUARDED_INPUTS']<1 or row['VALIDATED_KEY_LISTS']!=1):
            raise ValueError('invalid scheduled Julia worker')
    if specs:
        raise ValueError('missing VA worker')
    return len(rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    if args.check:
        rows=list(proof.load(args.destination))
    else:
        root=Path(os.environ['RUN'])
        rows=[capture(root,s) for s in proof.manifest.timing if s['route'] in 'CJ'
              and s['case']=='base-2' and s['mode']=='cpu' and s['workers']==1]
    print('validated',verify(rows))
    if not args.check:
        args.destination.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in rows))
