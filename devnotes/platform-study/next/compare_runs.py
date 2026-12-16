"""Reconcile a second run, ignoring volatile timings and absolute paths."""
import json,sys
from pathlib import Path
other=Path(sys.argv[1])/'receipts'
def read(p): return json.loads(p.read_text())
for p in sorted(Path('receipts').glob('*.json')):
    if p.name=='sessions.json':
        assert read(p)==read(other/p.name)
        print('raw sessions match')
        continue
    a,b=read(p),read(other/p.name)
    fields=['source','plan_hash','header','output','raw_worker','raw_adjusted','discrete_worker','adjusted_worker','id6_month2','changed','policies','ids']
    if 'strict' in a: fields+=['revision','input_hash','strict']
    for k in fields:
        assert a[k]==b[k],(p,k)
    print(p.name,'matched',len(fields),'fields')
for x in ['rs','cpp','py','jl','cs','mojo','codon']:
    def normalized(folder):
        rows=[json.loads(line) for line in (folder/(x+'.jsonl')).read_text().splitlines()]
        for row in rows: del row['wall']
        return rows
    assert normalized(Path('receipts'))==normalized(other)
    print(x,'scalar results match')
