"""Audit producer order, direct reads and model-only native diffs."""
import difflib
import json
from pathlib import Path
import re
import sys

home = Path(sys.argv[1]) / 'screen'
for route, filename in [('C','Source.cs'), ('J','revision.jl')]:
    def source(case, mode='recursive'):
        return (home/route/case/mode/'artifacts'/filename).read_text()

    for case in ('myga-base','myga-transfer','M-forward','M-reverse','U1',
                 'amount2-2','V-start','V-upstream','U2'):
        base = 'amount2-2' if case.startswith('V') or case in ('amount2-2','U2') else 'myga-base'
        before, after = source(base), source(case)
        row = dict(route=route, case=case, diff=''.join(difflib.unified_diff(
            before.splitlines(True),after.splitlines(True),base,case)))
        a = home / route / case / 'cpu/artifacts'
        if (a / filename).exists() and after != source(case,'cpu'):
            raise ValueError(f'{route} {case} source mismatch')
        if base == 'myga-base':
            if route == 'C':
                plan = json.loads((a/'plan.json').read_text())['order']
                names = {p['Id']:p['method'].split('(')[0].split('.')[-1].lower() for p in plan}
                graph = {names[p['Id']]:dict(position=i, reads=[names[r['producer']] for r in p['reads']],
                         sites=p['reads']) for i,p in enumerate(plan,1)
                         if names[p['Id']] in ('expenses','commissions')}
                generated = (a/'Generated.cs').read_text()
            else:
                generated = (a/'report.jl').read_text()
                plan = generated.split('const SCHEDULE_PLAN = ')[1]
                steps = re.findall(r'Instance\(:(\w+), \([^)]*\)\), \d+, \d+, \d+, \(field = [^)]*\), (.*?\])',plan)
                graph = {name:dict(position=i, reads=re.findall(r'Instance\(:(\w+)',edges),
                                   sites=edges) for i,(name,edges) in enumerate(steps,1)
                         if name in ('expenses','commissions')}
            row['graph'] = graph
            row['code'] = [line.strip() for line in generated.splitlines() if 'return ' in line and
                           any(x in line for x in ('maintenance *','CommRateAcq','comm_rate_acq'))]
            if case.startswith('M-'):
                a,b = ('expenses','commissions') if case == 'M-forward' else ('commissions','expenses')
                if graph[a]['position'] >= graph[b]['position'] or a not in graph[b]['reads']:
                    raise ValueError(row)
        print(json.dumps(row))
