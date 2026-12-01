"""Run the X-UNIT benchmark matrix, one fresh process per configuration; resumable.

usage: python run_all.py PLAN OUT.jsonl     (PLAN: main313 | ft | mem313 | headline)
Each line of OUT is bench.py's JSON. Single-thread runs are pinned with `taskset -c 0`;
multi-worker (3.14t) runs are unpinned, as the protocol says.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY313 = '/home/user/.venv-alm/bin/python'
PYFT = '/home/user/.venv-alm-ft/bin/python'
WHATS = ('R', 'V', 'K', 'total')


def plan(name):
    cfg = []
    if name == 'ac313':
        for n in (100, 5000, 10000, 20000):
            for rep in ('a', 'c'):
                for rt in ('compiled', 'export', 'live'):
                    for w in WHATS:
                        cfg.append((PY313, True, [rep, rt, str(n), w]))
    if name == 'main313':
        for n in (100, 5000, 10000, 20000):
            for rep in ('a', 'c'):
                for rt in ('compiled', 'export', 'live'):
                    for w in WHATS:
                        cfg.append((PY313, True, [rep, rt, str(n), w]))
            for rep in ('b', 'brows'):
                for w in WHATS + ('collect',):
                    cfg.append((PY313, True, [rep, 'compiled', str(n), w]))
        for rep in ('b', 'brows'):
            for w in ('total', 'collect'):
                cfg.append((PY313, True, [rep, 'export', '100', w]))
                cfg.append((PY313, True, [rep, 'live', '100', w]))
            cfg.append((PY313, True, [rep, 'export', '5000', 'total', '--repeats', '3']))
            cfg.append((PY313, True, [rep, 'live', '5000', 'total', '--repeats', '2']))
    elif name == 'mem313':
        for n in (100, 5000, 10000, 20000):
            for rep in ('a', 'b', 'brows', 'c'):
                cfg.append((PY313, True, [rep, 'compiled', str(n), 'total', '--mem']))
            for rep in ('a', 'c'):
                cfg.append((PY313, True, [rep, 'live', str(n), 'total', '--mem']))
        for rep in ('b', 'brows'):
            cfg.append((PY313, True, [rep, 'live', '5000', 'total', '--mem']))
    elif name == 'ft':
        for n in (10000, 20000):
            for rep in ('b', 'brows'):
                for wk in ('1', '4'):
                    for w in ('collect', 'total'):
                        cfg.append((PYFT, wk == '1', [rep, 'compiled', str(n), w, '--workers', wk]))
            for rep in ('a', 'c'):
                cfg.append((PYFT, True, [rep, 'compiled', str(n), 'total']))
    elif name == 'headline':
        for n in (10000, 20000):
            for rep in ('a', 'b', 'brows', 'c'):
                for w in WHATS + (('collect',) if rep in ('b', 'brows') else ()):
                    cfg.append((PY313, True, [rep, 'compiled', str(n), w]))
        for rep in ('a', 'c'):
            cfg.append((PY313, True, [rep, 'export', '10000', 'total']))
            cfg.append((PY313, True, [rep, 'live', '10000', 'total']))
    elif name == 'kernelpy':
        for rep in ('a',):
            for n in ('100', '1000'):
                cfg.append((PY313, True, [rep, 'compiled', n, 'total', '--kernel', 'python']))
    return cfg


def key(py, args):
    return json.dumps([py, args])


if __name__ == '__main__':
    out = Path(sys.argv[2])
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            if line.strip():
                done.add(json.loads(line)['_key'])
    for py, pin, args in plan(sys.argv[1]):
        k = key(py, args)
        if k in done:
            continue
        cmd = (['taskset', '-c', '0'] if pin else []) + [py, str(HERE / 'bench.py')] + args
        r = subprocess.run(cmd, cwd=HERE, capture_output=True, text=True, timeout=7200)
        lines = [l for l in r.stdout.splitlines() if l.startswith('{')]
        if r.returncode or not lines:
            rec = {'error': r.stderr[-3000:], 'returncode': r.returncode}
        else:
            rec = json.loads(lines[-1])
        rec['_key'] = k
        rec['_pinned'] = pin
        with open(out, 'a') as f:
            f.write(json.dumps(rec) + '\n')
        print(args, rec.get('min_s', rec.get('seconds')), rec.get('error', '')[-300:], flush=True)
