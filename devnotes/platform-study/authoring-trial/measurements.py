"""Summarize only complete timing series linked to the corresponding build."""
from pathlib import Path
from statistics import median
import json
import sys

folder=Path(sys.argv[1])
def rows(name):
    with open(folder/(name+'.jsonl')) as f:
        return [json.loads(s) for s in f]

batch=rows('batch')
cold=rows('clean')
live=rows('resident')
assert len(batch)==36 and len(cold)==18 and len(live)==18
for route in ['py','cs','jl']:
    result={}
    entry=json.loads((folder/'public'/(route+'-amount2.json')).read_text())
    for n in [1,4]:
        runs=[r for r in batch if r.get('worker') and r['route']==route and r['workers']==n]
        assert [x['rotation'] for x in runs]==list(range(5))
        assert all(x['binary']==entry['binary'] and not x['mismatches'] and x['count']==22*735 for x in runs)
        result['batch_'+str(n)]=median(x['worker']['runs_s'][0] for x in runs)
    trials=[r for r in cold if r['route']==route and 'rotation' in r]
    assert [x['rotation'] for x in trials]==list(range(5))
    for k in ['process_wall','native_checked','max_child_kib']:
        result[k]=median(x[k] for x in trials)
    series=[r for r in live if r['route']==route]
    assert [x['i'] for x in series]==list(range(6))
    result['first_load']=series[0]['load']
    for k in ['load','query','edit','assumption']:
        result[k]=median(x[k] for x in series[1:])
    print(route,json.dumps(result))
