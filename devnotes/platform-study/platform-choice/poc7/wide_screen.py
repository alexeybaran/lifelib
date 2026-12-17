"""One bounded pair per invocation. Reconcile shipped and timed workers before reporting."""
import argparse
import csv
import json
import os
from pathlib import Path
import statistics

import manifest
import performance

HERE=Path(__file__).resolve().parent


def load(path):
    if path.exists():
        for line in path.read_text().splitlines():
            yield json.loads(line)


def key(row):
    return row['route'],row['case'],row['mode']


def controls():
    with (HERE/'portfolio.csv').open() as f:
        return {key(r):r['artifact'] for r in csv.DictReader(f) if r['side']=='H' and r['status']=='pass'}


def shipped(root,spec):
    route,case,mode=key(spec)
    if route=='P' and mode=='recursive':
        rows=[r for r in load(root/'incumbent.jsonl') if r['case']==case and r['side']=='F'
              and ('csv' in r)==bool(os.environ.get('POC7_CSV_ROOT')) and 'wide' in r and r['timing']['book']=='shipped']
        if not rows:
            raise ValueError('missing compiled gather validation')
        return rows[-1]
    sub=Path('cpp/F-wide-csv' if os.environ.get('POC7_CSV_ROOT') else 'cpp/F-wide') if route=='P' else Path(route)/mode
    return json.loads((root/'portfolio'/case/sub/'validated.json').read_text())


def check_width(row,proof):
    k=key(row)
    if proof['case']!=row['case'] or proof['checked']['strict_errors'] or len(proof['artifact'])!=64:
        raise ValueError(('wrong validation',k))
    reference=next(r for r in load(HERE/'evidence/runs.jsonl') if key(r)==k)
    horizon={'ulsg':757,'myga':495,'va':735}[row['product']]
    if proof['checked']['values']!=row['fields']*reference['ids']*horizon:
        raise ValueError(('wrong report width',k))
    return reference


def verify(record):
    spec=next(r for r in manifest.timing if key(r)==key(record) and r['workers']==record['workers'])
    if any(record[k]!=v for k,v in spec.items()) or record['qualified'] is not False:
        raise ValueError('workload mismatch')
    ref=check_width(record,record['validation'])
    if record.get('error'):
        raise ValueError('failed pair')
    origin={'P':'effective.json','C':'Source.cs','J':'revision.jl'}[spec['route']]
    if record['source']!=ref['artifacts'][origin]:
        raise ValueError('changed editable model')
    if record['F']['artifact']!=record['validation']['artifact'] or record['H']['artifact']!=controls()[key(record)]:
        raise ValueError('unmatched artifacts')
    for side in 'HF':
        result=record[side]
        performance.passes(result)
        if result['stamp']['exit'] or result['checked']['values']*ref['ids']!=record['validation']['checked']['values']:
            raise ValueError('invalid process or aggregate shape')
    if record['route']=='C' and record['mode']=='cpu':
        counters=record['F']['worker']['handover']
        if len(counters)!=record['workers'] or sum(p['runs'] for p in counters)!=record['policies']*4:
            raise ValueError('incomplete schedule')
    ratio=min(record['H']['runs_s'])/min(record['F']['runs_s'])
    if ratio!=record['ratio']:
        raise ValueError('ratio drift')
    return ratio


def collect(root,dest):
    dest.mkdir(parents=True,exist_ok=True)
    records=[]
    for path in sorted(root.glob('migration-*.jsonl')):
        for row in load(path):
            if row['phase']!='diagnostic':
                continue
            if 'error' not in row:
                if 'validation' not in row:
                    row['validation']=shipped(root,row)
                verify(row)
            records.append(row)
    path=dest/'pairs.jsonl'
    path.write_text(''.join(json.dumps(r,sort_keys=True)+'\n' for r in records))
    return table(path)


def table(path):
    groups={}
    for row in load(path):
        env=row.get('F',{}).get('stamp',{}).get('settings',{})
        settings='release' if env.get('DOTNET_TC_QuickJitForLoops')=='0' else 'default'
        k=key(row)+(row['workers'],settings)
        if 'error' not in row:
            verify(row)
        groups.setdefault(k,[]).append(row)
    lines=['# Development comparisons against the pinned handover','',
           'Each pair runs the matched control and the editable candidate in fresh processes. Times include projection and reduction. Recovery uses the median of paired warm minima ratios. A single pair gives a diagnostic only. No pair in this table earns confirmation credit.','',
           '| Product revision | Route | Mode | Workers | JIT | Pairs | H seconds | F seconds | Recovery |',
           '|---|---|---|---:|---|---:|---:|---:|---:|']
    for (route,case,mode,w,settings),pairs in sorted(groups.items(),key=lambda x:x[0][1:]+x[0][:1]):
        valid=[p for p in pairs if 'error' not in p]
        if len({p['F']['artifact'] for p in valid})>1:
            raise ValueError('separate different builds')
        if not valid:
            continue
        h,f=[statistics.median(min(r[s]['runs_s']) for r in valid) for s in 'HF']
        recovery=statistics.median(r['ratio'] for r in valid)
        lines.append(f'| {case} | {route} | {mode} | {w} | {settings} | {len(valid)} | {h:.4f} | {f:.4f} | {recovery:.1%} |')
    errors=sum('error' in r for pairs in groups.values() for r in pairs)
    lines.extend(['',f'Failed attempts retained in this journal are excluded from ratios ({errors}).',''])
    return '\n'.join(lines)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination',type=Path)
    args=parser.parse_args()
    root=Path(os.environ['RUN'])
    if root.name not in ('compact-handover','wide-handover','turbo-handover','reuse-handover','split-handover','prefix-handover','fast-handover','interior-handover','dense-handover','rows-handover'):
        raise ValueError('select a separate converter workspace')
    report=collect(root,args.destination)
    (args.destination/'results.md').write_text(report)
    print(report)
