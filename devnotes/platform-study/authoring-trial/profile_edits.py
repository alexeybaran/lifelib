"""Supplementary external stopwatch around unchanged frozen clients, never used for acceptance edits."""
import resource
import subprocess
import time
import statistics
from native import native
from collect import *

def clean(public,route):
    # A new producer and stage, no compiler artifact from the previous job.
    with tempfile.TemporaryDirectory() as d:
        work=Path(d)
        for ext in ['json','npz']:
            p=work/('amount2-2.'+ext)
            p.symlink_to(public/p.name)
        start=time.monotonic()
        native(work,route,['amount2'])
        t=time.monotonic()
        trial(work,route,'amount2')
        done=time.monotonic()
        record=e.read(work/f'{route}-amount2.json')
        check(record['runs'][0]['hashes']==e.read(public/f'{route}-amount2.json')['runs'][0]['hashes'],'nonrepeatable')
        print(json.dumps(dict(route=route,native_checked=t-start,total=done-start,
              producer=e.read(work/(route+'2')/'amount2.json')['native'],
              build=record['build'],binary=record['binary'],plan=record['plan'],
              max_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)))

if __name__=='__main__':
    public=Path(sys.argv[1])
    if len(sys.argv)>2:
        clean(public,sys.argv[2])
    else:
        samples=[]
        for i in range(5):
            for r in ROUTES[i%3:]+ROUTES[:i%3]:
                t=time.monotonic()
                result=subprocess.check_output([sys.executable,__file__,public,r],text=True)
                wall=time.monotonic()-t
                row=json.loads(result.splitlines()[-1])
                row.update(rotation=i,process_wall=wall)
                print(json.dumps(row),flush=True)
                samples.append(row)
        for r in ROUTES:
            print(json.dumps(dict(route=r,medians={k:statistics.median(s[k] for s in samples if s['route']==r)
                   for k in ['native_checked','total','process_wall','max_child_kib']})))
