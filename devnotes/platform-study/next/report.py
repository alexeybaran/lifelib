"""Cross-check expected changes; issue a table only for complete trials."""
from pathlib import Path
import json,sys
if not __debug__: raise RuntimeError('requires assertions')
folder=Path('receipts')
def read(k): return json.loads((folder/(k+'.json')).read_text())
assert len((folder/'status').read_text().splitlines())==5
assert all(x.startswith('0 ') for x in (folder/'status').read_text().splitlines())
base=read('base')
assert base['plan_hash'].startswith('e4c3998395')
for k,n in [('fee',3824),('withdrawal',55320)]:
    r=read(k)
    assert r['plan_hash']==base['plan_hash'] and r['output']==base['output']
    assert r['raw_worker']==r['raw_adjusted']==n and r['adjusted_worker']==0
assert abs(read('fee')['id6_month2'][0]-293.535887)<1e-6
assert read('lag2')['raw_worker']==0 and read('lag2')['changed']==24
print('# Fresh VA builds\n')
print('Each row uses one independent O1 build and one shipped worker. Times are descriptive. Build includes staging, lowering and linking. No pass was timed for ranking. Changes are relative to shipped raw values at the specified tolerance.\n')
print('| Revision | Changed entries | Policies | Continuous errors | Decision errors | Build s |')
print('|---|---:|---:|---:|---:|---:|')
for case in json.load(open('manifest.json'))['cases']+['extra-upstream','extra-credit','extra-two']:
    name=case if case.startswith('extra') else 'fix-'+case
    r=read(name)
    assert r['strict']['ids']==r['ids']==list(range(1,24))
    for k,n in [('continuous',338100),('decisions',371910)]:
        row=r['strict'][k]
        assert row['entries']==n and row['violations']==0
    assert not any(r[k] for k in ('raw_worker','raw_adjusted','adjusted_worker','discrete_worker'))
    assert (r['changed']==0)==(case in ('base','three','restore','extra-two'))
    print(f"| [{case}](receipts/{name}.json) | {r['changed']:,} | {r['policies']} | 0 | 0 | {r['build_wall']:.2f} |")
assert read('fix-restore')['revision']==read('fix-base')['revision']
assert read('fix-guard')['output']==read('lag2')['output']==read('fix-lag2')['output']
assert read('fix-double')['output']==read('spike0.02')['output']
assert read('fix-credit')['changed']==6125 and read('extra-two')['output']==base['output']
if len(sys.argv)>1:
    print('\n## Scalar probe seconds by helper factor\n\n| Entry | ×1 | ×2 | ×3 |\n|---|---:|---:|---:|')
    for lang in ['cpp','py','cs','jl','rs','codon','mojo']:
        rows=[json.loads(line) for line in (folder/(lang+'.jsonl')).read_text().splitlines()]
        assert [(r['factor'],r['checked']) for r in rows]==[(1,138),(2,138),(3,138)]
        print(f'| [{lang}](receipts/{lang}.jsonl) | '+' | '.join(f"{r['wall']:.3f}" for r in rows)+' |')
    print('\nEach observation includes writing source, launch, any compiler work and validation. Caches, drivers and startup boundaries differ. These do not measure recurring throughput or C5.')
