"""Cross-check the newly generated VA lag-2 plan on the pinned Rust host."""
import hashlib
import json
import os
import sys
from pathlib import Path
import subprocess
import tempfile
from time import perf_counter

import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(*args):
    start = perf_counter()
    p = subprocess.run(['bash','run.sh',*args],cwd=host,check=True,capture_output=True,text=True)
    data = json.loads(p.stdout.splitlines()[-1])
    data['parent_seconds'] = perf_counter()-start
    if data['ok'] is not True:
        raise RuntimeError(data)
    return data


here = Path(__file__).resolve().parent
host = here/'build/rust'
sys.path.insert(0,str(here.parent))
from frozen import reference
source = Path(sys.argv[1]).resolve()
trusted = reference(source)
plan = source/'schedule/va.json'
inputs = here.parents[1]/'round2/va-inputs'
work = Path(tempfile.mkdtemp(dir=here/'build'))
stage = host.parent/'schedule/va.json'
stage.parent.mkdir(exist_ok=True)
model = json.loads(plan.read_text())
model['inputs']['dir'] = str(inputs)
stage.write_text(json.dumps(model))
(work/'data/va').mkdir(parents=True)
for component in ('data','data.json','results.json'):
    (work/'data/va'/component).symlink_to(inputs/component)
flags = '-C target-cpu=native -C llvm-args=-fp-contract=off'
os.environ.update(PILOT_BUILD_DIR=str(work),CARGO_NET_OFFLINE='true',
                  PILOT_REPS='7', RB_PGO='0', RB_HOST_RUSTFLAGS=flags)
result = dict(source=digest(plan), flags=flags, mode='CPU FP64', comparisons={})
result['build'] = command('loop-build','va','f64')
result['generated'] = digest(work/'va/f64/model.rs')
result['binary_bytes'] = (work/'va/f64/rbk').stat().st_size
result['runs'] = []
for workers in (1,4):
    out = work/f'out{workers}'
    out.mkdir()
    result['runs'].append(command('loop-run','va','shipped',str(workers),'f64',str(out)))
    run = result['runs'][-1]
    if (run['workers'],run['policies'],run['precision'],run['errors']['flags'],run['errors']['policies']) != (workers,23,'f64',0,0):
        raise ValueError(run)
    for file,dtype in [('va_results.bin','<f8'),('discrete_shipped.bin','<i8')]:
        reference = trusted.parent/file
        candidate = out/file
        if reference.stat().st_size != candidate.stat().st_size or reference.stat().st_size%8:
            raise ValueError(f'Invalid sizes for {file}')
        a,b = (np.fromfile(path,dtype=dtype) for path in (reference,candidate))
        if dtype == '<f8':
            if a.size != 23*20*735:
                raise ValueError(a.size)
            ok = np.isfinite(a)&np.isfinite(b)&(abs(a-b)<=1e-6+1e-10*abs(a))&((a!=0)|(b==0))
        else:
            if a.size != 23*22*735:
                raise ValueError(a.size)
            ok = a==b
        if not ok.all():
            i = np.flatnonzero(~ok)[0]
            raise ValueError(f'{workers} {file} {i} {a[i]} {b[i]}')
        result['comparisons'][f'{workers}/{file}'] = dict(n=a.size,reference=digest(reference),
            candidate=digest(candidate),max_abs=float(abs(a-b).max(initial=0)))
result['status'] = 'PASS'
print(json.dumps(result,indent=2))
