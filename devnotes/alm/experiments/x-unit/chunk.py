"""Run a list of configurations sequentially, each in a fresh process (called under quiet-run).

usage: python chunk.py CONFIGS.json  -> one JSON line per configuration: {"_key":..., ...result}
CONFIGS.json: [[python, pinned, script, [args...]], ...]
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

for py, pin, script, args in json.loads(Path(sys.argv[1]).read_text()):
    cmd = (['taskset', '-c', '0'] if pin else []) + [py, str(HERE / script)] + args
    r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=900)
    lines = [l for l in r.stdout.splitlines() if l.startswith('{')]
    rec = json.loads(lines[-1]) if (lines and not r.returncode) else {
        'error': r.stderr[-3000:], 'returncode': r.returncode}
    rec.update({'_key': json.dumps([py, script, args]), '_pinned': pin, '_script': script})
    print(json.dumps(rec), flush=True)
