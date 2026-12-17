"""External inspection of native replay reports, generated schedules and timing pairs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

import csv_audit
import csv_compare
import source_diagnostics

HERE = Path(__file__).resolve().parent
BASE = ('myga-base','base-2','ulsg-base')


def read(file):
    return json.loads(file.read_text())


def proof(root, reports, route, case, mode):
    spec = csv_compare.select(route,case,mode,1)
    products = HERE.parents[3]/'lifelib/libraries/uslib/products'
    row = csv_compare.preflight(root,reports,products,spec,True)
    if route=='C':
        artifact = reports/'native-cs-pilot'/case/mode/'artifacts'/mode
        folder, = [f.parent for f in artifact.glob('*/verified.sha256')]
        source = folder/'Generated.cs'
        plan = read(folder/'plan.json')
        record = read(reports/f'C-{case}-{mode}'/'receipt.json')
        if csv_audit.digest(source)!=record['generated'].lower():
            raise ValueError('generated source mismatch')
        if mode=='cpu':
            if record['handover']['fallbacks'] or not record['handover']['runs']:
                raise ValueError('unexpected checked path')
            row.update(phases=len(plan['schedule']['order']), schedule=plan['pilot'])
        else:
            row['storage']=dict(Counter(cell['storage'] for cell in plan['layout']))
            if not any(k.startswith('Pilot.Runtime.Memo') for k in row['storage']):
                raise ValueError('missing toolkit caches')
    else:
        folder = reports/'julia'/case/mode/'verify-bench/artifacts'
        source = folder/'report.jl'
        code = source.read_text()
        if mode=='cpu':
            if 'const SCHEDULE_REPLAY = true' not in code or 'function month_ng(' not in code:
                raise ValueError('missing replay phases')
            line, = [s for s in code.splitlines() if 'const SCHEDULE_PLAN =' in s]
            phases = re.findall(r'\(Instance\(:(\w+), \([^)]*\)\), (\d+), -?\d+, \d+, \(field',line)
            status = json.loads((reports/f'J-{case}-{mode}.log').read_text().splitlines()[0])
            if len(phases)!=status['scheduled_instances'] or status['demand_cell_methods']:
                raise ValueError('schedule mismatch')
            cache, = [s for s in code.splitlines() if 'const REPLAY_MONTH_CACHED =' in s]
            dense = re.search(r'const DENSE_SKIPPED = (\d+)',code)
            skipped = int(dense[1]) if dense else 0
            row.update(phases=len(phases),delayed=sum(int(d)>0 for _,d in phases),
                       first_full=max(int(d) for _,d in phases),dense_skipped=skipped,
                       month_cached=cache.count('Instance('))
        else:
            if 'const RECURSIVE_BACKEND = :PilotCoreSpace' not in code or 'POWER_SITES' in code:
                raise ValueError('missing PilotCore report')
            row['cells']=code.count('@cell function ')
    if mode=='cpu':
        archive = root/'portfolio'/case/spec['control']/'cpu/schedule'/(spec['product']+'.json')
        plan = read(archive)
        row['control_schedule']=dict(phases=len(plan['month']['cells']),
            delays=[col['delay'] for col in plan['quantities']],
            month_cached=sum(bool(f.get('month_cached')) for f in plan['pure_functions']))
    row['generated']=csv_audit.digest(source)
    return row


def verified_pairs(proofs, pairs, updates=()):
    expected={(r,c,m) for r in ('C','J') for c in csv_audit.CASES for m in csv_audit.MODES}
    by_key={(p['route'],p['case'],p['mode']):p for p in proofs}
    if set(by_key)!=expected or len(proofs)!=len(expected):
        raise ValueError('incomplete or duplicate report')
    seen=set()
    for p in updates:
        k=(p['route'],p['case'],p['mode'])
        prev=by_key[k]
        if k in seen or any(p[f]!=prev[f] for f in ('control','csv','checked')):
            raise ValueError('incompatible replay update')
        seen.add(k)
        by_key[k]=p
    for p in by_key.values():
        if p['checked']['strict_errors'] or not p['checked']['values']:
            raise ValueError('failed shipped report')
    for row in pairs:
        proof=by_key[source_diagnostics.key(row)[:3]]
        if any(proof[k]!=v for k,v in row['proof'].items()) or proof['artifact']!=row['F']['artifact']:
            raise ValueError('unmatched verified build')
    return render(pairs)


def render(pairs):
    lines=['# Matched native replay measurements','',
           'One row per matched pair. H is the pinned control and F the editable native worker. '
           'Ratios divide control time by candidate time. Values above one favor the candidate. '
           'The cold wall columns include compilation, startup and all passes. '
           'These diagnostics do not count as confirmation.','',
           '| Route | Case | Mode | Workers | H best s | F best s | Best ratio | Median ratio | First ratio | H / F wall s |',
           '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for row in pairs:
        if row['profile']!='pilot-replay' or row['F']['worker']['driver']!='pilot-replay':
            raise ValueError('wrong profile')
        ratio=source_diagnostics.inspect(row,csv_compare.select(*source_diagnostics.key(row)))
        h,f=row['H'],row['F']
        lines.append(f"| {row['route']} | {row['case']} | {row['mode']} | {row['workers']} | "
                     f"{min(h['runs_s']):.4f} | {min(f['runs_s']):.4f} | {ratio['best']:.4f} | "
                     f"{ratio['median']:.4f} | {ratio['first']:.4f} | {h['stamp']['wall_s']:.2f} / {f['stamp']['wall_s']:.2f} |")
    return '\n'.join(lines)+'\n'


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('reports',type=Path)
    parser.add_argument('--pairs',action='store_true')
    parser.add_argument('--proofs',type=Path)
    parser.add_argument('--updates',type=Path)
    parser.add_argument('--mode',choices=csv_audit.MODES)
    parser.add_argument('--route',choices=['C','J'])
    parser.add_argument('--base',action='store_true')
    args=parser.parse_args()
    if args.pairs:
        pairs=[json.loads(s) for s in (args.reports/'diagnostics.jsonl').read_text().splitlines()]
        if args.proofs:
            proofs=[json.loads(s) for s in args.proofs.read_text().splitlines()]
            updates=[json.loads(s) for s in args.updates.read_text().splitlines()] if args.updates else []
            print(verified_pairs(proofs,pairs,updates),end='')
        else:
            print(render(pairs),end='')
    else:
        for route in ([args.route] if args.route else ['C','J']):
            for case in (BASE if args.base else csv_audit.CASES):
                for mode in ([args.mode] if args.mode else csv_audit.MODES):
                    print(json.dumps(proof(args.root,args.reports,route,case,mode),sort_keys=True),flush=True)
