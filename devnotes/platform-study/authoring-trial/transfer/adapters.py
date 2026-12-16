"""Probe whether the frozen native entry points can ingest the MYGA book."""
import os
from pathlib import Path
import tempfile
import subprocess
import sys
import json

root = Path(__file__).resolve().parents[1]
env = dict(os.environ, POC_BOOK=str(root.parent/'round2/myga-inputs'))
results = {}
for lang in ['py','cs','jl']:
    with tempfile.TemporaryDirectory() as out:
        r = subprocess.run([sys.executable,root/lang/'route.py',out,'base'],
                           cwd=root, env=env,capture_output=True,text=True)
        assert r.returncode and not (Path(out)/'base.bin').exists()
        results[lang] = dict(exit=r.returncode, stderr=r.stderr.replace(out,'<out>'),status='safe refusal')
print(json.dumps(results,indent=2))
