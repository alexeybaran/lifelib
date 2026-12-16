"""Outside the candidate namespace. Validate the worker artefacts and raw report."""
from pathlib import Path
import sys
import json
from check_release import verify, e

root=Path(sys.argv[1]).resolve()
r=e.read(root/'result.json')
stage=root/'out'
row=dict(stage=str(stage), case='amount2', model='va', source=r['source'], plan_hash=r['plan'],
         binary=r['binary'], header=r['header'], schema=e.digest(stage/'results.json'),
         cuda=e.digest(stage/'cpp/build/va/f64/bin/kernel.cu'), worker=r['run'], outputs=r['outputs'])
checked=verify(row, 'result')
checked.update(files=e.digest(root/'files'), trace=e.digest(stage/'trace'))
print(json.dumps(checked))
