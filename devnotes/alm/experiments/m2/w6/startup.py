"""Interpreter start-up as the campaign starts a process: wall from just before the fork
(time.time() in the driver) to the first line of the child (time.time() printed by
``python -c``), taskset -c 3, 20 processes.  Used by summ.py for the whole-run figures (the
campaign's process wall also holds the exit, which for a live model is its teardown).
-> results/startup.json"""
import json
import statistics as stt
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = '/root/.venv-alm/bin/python'
xs = []
for i in range(20):
    a = time.time()
    out = subprocess.run(['taskset', '-c', '3', PY, '-c', 'import time; print(repr(time.time()))'],
                         capture_output=True, text=True).stdout
    xs.append(float(out) - a)
r = dict(median=stt.median(xs), min=min(xs), max=max(xs), n=len(xs), all=xs,
         loadavg=open('/proc/loadavg').read().split()[:3])
(HERE / 'results' / 'startup.json').write_text(json.dumps(r, indent=1))
print(r['median'], r['min'], r['max'])
