"""Run the reported X-UNIT timings under the machine-wide lock, several fresh-process
configurations per lock hold (each hold planned under ~2.5 minutes). Resumable.

usage: python run_locked.py [OUT.jsonl]
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUIET = '/home/user/alm_build/quiet-run'
PY = '/home/user/.venv-alm/bin/python'
FT = '/home/user/.venv-alm-ft/bin/python'


def b(rep, rt, n, what, *extra, py=PY, pin=True):
    return [py, pin, 'bench.py', [rep, rt, str(n), what, *extra]]


def co(rep, *extra):
    return [PY, True, 'bench_cohort.py', [rep, *extra]]


CHUNKS = [
    [b('a', 'compiled', 10000, w) for w in ('R', 'V', 'K', 'total')]
    + [b('a', 'compiled', n, 'total') for n in (100, 5000, 20000)],
    [b('b', 'compiled', 10000, w) for w in ('collect', 'total')],
    [b('b', 'compiled', 10000, w) for w in ('R', 'V', 'K')],
    [b('brows', 'compiled', 10000, w) for w in ('collect', 'total', 'R', 'V', 'K')],
    [b('c', 'compiled', 10000, w) for w in ('R', 'V', 'K')],
    [b('c', 'compiled', 10000, 'total')],
    [b(r, 'compiled', n, 'total') for n in (100, 5000) for r in ('b', 'brows', 'c')],
    [b('brows', 'compiled', 20000, 'total'), b('b', 'compiled', 20000, 'collect')],
    [b('c', 'compiled', 20000, 'total')],
    [b('a', rt, n, 'total') for rt in ('export', 'live') for n in (100, 10000)]
    + [b(r, 'export', 100, 'total') for r in ('b', 'brows')],
    [b(r, 'live', 100, 'total') for r in ('b', 'brows')],
    [b('c', rt, 10000, 'total') for rt in ('export', 'live')],
    [b(r, 'export', 1000, 'total', '--repeats', '3') for r in ('b', 'brows')],
    [b(r, 'compiled', 10000, 'collect', '--workers', w, py=FT, pin=(w == '1'))
     for r in ('b', 'brows') for w in ('1', '4')],
    [b(r, 'compiled', 10000, 'total', '--workers', w, py=FT, pin=(w == '1'))
     for r in ('brows',) for w in ('1', '4')] + [b('b', 'compiled', 10000, 'total', '--workers', '4', py=FT, pin=False)],
    [b(r, 'compiled', 20000, 'collect', '--workers', '4', py=FT, pin=False) for r in ('b', 'brows')],
    [co('a', '--part', 'dead'), co('a', '--part', 'cohorts')],
    [co('c', '--part', 'dead')],
    [co('c', '--part', 'cohorts')],
    [co('b', '--part', 'dead', '--ratios', '0,1')],
    [co('b', '--part', 'dead', '--ratios', '3')],
    [co('b', '--part', 'dead', '--ratios', '9')],
    [co('b', '--part', 'cohorts')],
    # memory: one fresh process per configuration (RSS; the timing in it is a single run)
    [b(r, 'compiled', n, 'total', '--mem') for n in (100, 10000) for r in ('a', 'b', 'brows', 'c')],
    [b(r, 'compiled', 20000, 'total', '--mem') for r in ('a', 'b', 'brows', 'c')],
    [b(r, 'live', 10000, 'total', '--mem') for r in ('a', 'c')] + [b(r, 'live', 100, 'total', '--mem') for r in ('b', 'brows')],
]

if __name__ == '__main__':
    out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / 'results' / 'locked.jsonl')
    done = set()
    if out.exists():
        done = {json.loads(l)['_key'] for l in out.read_text().splitlines()
                if l.strip() and 'error' not in json.loads(l)}
    for chunk in CHUNKS:
        todo = [c for c in chunk if json.dumps([c[0], c[2], c[3]]) not in done]
        if not todo:
            continue
        with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False) as f:
            json.dump(todo, f)
        r = subprocess.run([QUIET, PY, str(HERE / 'chunk.py'), f.name], cwd=HERE,
                           capture_output=True, text=True)
        m = re.search(r'\[quiet-run\] loadavg at start: ([\d.]+) ([\d.]+) ([\d.]+)', r.stderr)
        lock_load = [float(x) for x in m.groups()] if m else None
        for line in r.stdout.splitlines():
            if not line.startswith('{'):
                continue
            rec = json.loads(line)
            rec['lock_load_at_start'] = lock_load
            rec['_locked'] = True
            with open(out, 'a') as fo:
                fo.write(json.dumps(rec) + '\n')
            print(rec['_key'][-70:], rec.get('cpu_min_s', rec.get('min_s')), lock_load,
                  rec.get('error', '')[-300:], flush=True)
        if r.returncode:
            print('chunk failed', r.returncode, r.stderr[-1000:], flush=True)
