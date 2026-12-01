"""Run the reported X-UNIT measurements, each configuration as ONE short `quiet-run` invocation
(machine-wide lock; load at start recorded). Resumable.

usage: python run_locked.py PLAN [OUT.jsonl]     PLAN: core | rt | ft | mem | cohort | all
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUIET = '/home/user/alm_build/quiet-run'
PY = '/home/user/.venv-alm/bin/python'
FT = '/home/user/.venv-alm-ft/bin/python'
W = ('R', 'V', 'K', 'total')


def plan(name):
    c = []      # (python, pinned, script, args)
    if name in ('core', 'all'):
        for rep in ('a', 'b', 'brows', 'c'):
            for w in W + (('collect',) if rep in ('b', 'brows') else ()):
                c.append((PY, True, 'bench.py', [rep, 'compiled', '10000', w]))
        for n in ('100', '5000', '20000'):
            for rep in ('a', 'b', 'brows', 'c'):
                c.append((PY, True, 'bench.py', [rep, 'compiled', n, 'total']))
        for rep in ('b', 'brows'):
            c.append((PY, True, 'bench.py', [rep, 'compiled', '20000', 'collect']))
    if name in ('rt', 'all'):
        for rep in ('a', 'c'):
            for rt in ('export', 'live'):
                for n in ('100', '10000'):
                    c.append((PY, True, 'bench.py', [rep, rt, n, 'total']))
        for rep in ('b', 'brows'):
            for rt in ('export', 'live'):
                c.append((PY, True, 'bench.py', [rep, rt, '100', 'total']))
            c.append((PY, True, 'bench.py', [rep, 'export', '1000', 'total', '--repeats', '3']))
        c.append((PY, True, 'bench.py', ['b', 'live', '1000', 'total', '--repeats', '1']))
    if name in ('ft', 'all'):
        for rep in ('b', 'brows'):
            for wk in ('1', '4'):
                for w in ('collect', 'total'):
                    c.append((FT, wk == '1', 'bench.py', [rep, 'compiled', '10000', w, '--workers', wk]))
            for wk in ('1', '4'):
                c.append((FT, wk == '1', 'bench.py', [rep, 'compiled', '20000', 'collect', '--workers', wk]))
    if name in ('mem', 'all'):
        for n in ('100', '10000', '20000'):
            for rep in ('a', 'b', 'brows', 'c'):
                c.append((PY, True, 'bench.py', [rep, 'compiled', n, 'total', '--mem']))
        for rep in ('a', 'c'):
            c.append((PY, True, 'bench.py', [rep, 'live', '10000', 'total', '--mem']))
    if name in ('cohort', 'all'):
        for rep in ('a', 'c'):
            c.append((PY, True, 'bench_cohort.py', [rep, '--part', 'dead']))
            c.append((PY, True, 'bench_cohort.py', [rep, '--part', 'cohorts']))
        for ratios in ('0,1', '3', '9'):
            c.append((PY, True, 'bench_cohort.py', ['b', '--part', 'dead', '--ratios', ratios]))
        c.append((PY, True, 'bench_cohort.py', ['b', '--part', 'cohorts']))
    return c


if __name__ == '__main__':
    out = Path(sys.argv[2] if len(sys.argv) > 2 else HERE / 'results' / 'locked.jsonl')
    done = set()
    if out.exists():
        done = {json.loads(l)['_key'] for l in out.read_text().splitlines() if l.strip()}
    for py, pin, script, args in plan(sys.argv[1]):
        key = json.dumps([py, script, args])
        if key in done:
            continue
        cmd = [QUIET] + (['taskset', '-c', '0'] if pin else []) + [py, str(HERE / script)] + args
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=3600)
        lines = [l for l in r.stdout.splitlines() if l.startswith('{')]
        rec = json.loads(lines[-1]) if (lines and not r.returncode) else {
            'error': r.stderr[-3000:], 'returncode': r.returncode}
        m = re.search(r'\[quiet-run\] loadavg at start: ([\d.]+) ([\d.]+) ([\d.]+)', r.stderr)
        rec['lock_load_at_start'] = [float(x) for x in m.groups()] if m else None
        rec.update({'_key': key, '_pinned': pin, '_script': script, '_locked': True})
        with open(out, 'a') as f:
            f.write(json.dumps(rec) + '\n')
        print(script, args, rec.get('cpu_min_s', rec.get('min_s', rec.get('seconds'))),
              rec.get('lock_load_at_start'), rec.get('error', '')[-300:], flush=True)
