"""Use the earlier exact-key fixture as ordinary modelx authoring input."""
from pathlib import Path
import importlib.util
import json
import sys
import tempfile

here = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('candidate',here/'p/run.py')
candidate=importlib.util.module_from_spec(spec)
spec.loader.exec_module(candidate)
import type_probe
sys.path.insert(0,str(here/"p"))
sys.path.insert(0,str(here.parent/'end-to-end-trial/eval'))
import check

home=Path(sys.argv[1])
candidate.authored=lambda case, original: type_probe.change(case)
for mode in ('cpu','recursive'):
    with tempfile.TemporaryDirectory() as tmp:
        report=Path(tmp)/'report'
        candidate.run('typed',mode,report)
        receipt=check.validate(report,'amount2-2',home/'gold')
        receipt.pop('checked_s')
        receipt.update(route='P',mode=mode,case='keys',
                       model=candidate.e.digest(report.parent/'artifacts/effective.json'))
        print(json.dumps(receipt),flush=True)
