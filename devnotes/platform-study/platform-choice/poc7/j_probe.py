"""Measure two complete cycles before committing to a large Julia VA run."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import tempfile

import manifest
import nativebench
import performance
from incumbent import controls


def probe(root,case,workers):
    spec,=[r for r in manifest.timing if (r['case'],r['mode'],r['workers'],r['route'])==
           (case,'cpu',workers,'J')]
    target=spec['policies']
    n=46
    record=nativebench.julia(root,case,'cpu',workers,n)
    samples=performance.passes(record)
    cold=record['worker']['warmup_s']
    # Assume at least the slowest warm rate for each pass including warmup.
    # This extrapolation is only a triage signal, never a benchmark result.
    estimate=cold+(4*target/n-1)*float(max(samples))
    receipt=dict(case=case,workers=workers,policies=n,artifact=record['artifact'],
                 target=target,estimate_s=estimate,qualified=False,result=record)
    controls.append(root/'j-probes.jsonl',receipt)
    print(json.dumps({k:v for k,v in receipt.items() if k!='result'}),flush=True)
    return estimate


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case',choices=('base-2','amount2-2'))
    parser.add_argument('--workers',type=int,choices=(1,4,8),default=1)
    parser.add_argument('--fresh',action='store_true',help='stage a separate worker in scratch')
    args=parser.parse_args()
    root=Path(os.environ['RUN'])
    with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.fresh:
            stage=Path(tempfile.mkdtemp(prefix='j-probe-',dir=root))
            print(stage,flush=True)
            for name in ('screen','gold'):
                (stage/name).symlink_to(root/name,target_is_directory=True)
            root=stage
            nativebench.julia(root,args.case,'cpu',1)
        raise SystemExit(2 if probe(root,args.case,args.workers)>600 else 0)
