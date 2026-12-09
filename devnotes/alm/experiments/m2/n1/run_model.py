"""Run form K or C (live, exported or compiled) on run 0's path.

usage: python run_model.py check FORM KIND N        bit-equality of runs 0 (first) and 1 (repeat)
       quiet-run taskset -c 3 python run_model.py time FORM KIND N [REPS]   -> results/time.jsonl
KIND: live | ex (exported, Python) | cy (compiled).  Items: Run[r], r < 5 the reference run
(opening ratio x liabilities), r >= 5 the Bermuda amounts (results/b_sequence.json).
"""
import json, os, pickle, resource, sys, time
from pathlib import Path
import nenv  # noqa: F401
import numpy as np
import ref
import nalm

HERE = Path(__file__).resolve().parent
B_SEQ = json.load(open(HERE / 'results' / 'b_sequence.json'))
AMOUNTS = [0.0] * 5 + list(B_SEQ)
ROOT = Path(os.environ.get('N1_BUILD', '/root/alm_build/m2/n1'))
TAG = 'c2' if ROOT.name == 'c2' else 'base'      # the compiler variant of the builds
_pc = time.perf_counter


def load(form, kind, n):
    sys.setrecursionlimit(100000)
    t0 = _pc()
    path, spec, S, mis, info = ref.setup(n)
    refs, tb = nalm.path_arrays(path, spec, S)
    t_path = _pc() - t0
    name = 'N' + form
    if kind == 'live':
        m = (nalm.build_k if form == 'K' else nalm.build_c)(refs, tb, AMOUNTS, name=name)
    else:
        sub = form if form == 'K' else ('C100' if n <= 100 else 'C5000')
        d = ROOT / sub / ('cy' if kind == 'cy' else '')
        sys.path.insert(0, str(d))
        mod = __import__(f'{name}_nomx_cy' if kind == 'cy' else f'{name}_nomx')
        m = mod.mx_model
        nalm.attach(m, refs, tb, AMOUNTS)
    return m, tb, t_path, path


def one(m, r):
    c0 = time.process_time()
    t0 = _pc()
    s = m.Run[r]
    t1 = _pc()
    cr, v = nalm.run_months(s)
    t2 = _pc()
    return s, cr, v, dict(item_s=t1 - t0, run_s=t2 - t1, wall_s=t2 - t0, cpu_s=time.process_time() - c0)


def check(form, kind, n):
    m, tb, _, _ = load(form, kind, n)
    R = pickle.load(open(f'/root/alm_build/m2/n1/ref_{n}.pkl', 'rb'))
    rc = np.array([x['cash_rep'] for x in R['months']])
    rv = np.array([x['value'] for x in R['months']])
    out = {}
    for r in (0, 1):
        s, cr, v, tm = one(m, r)
        out[f'run{r}'] = dict(cash_maxabs=float(np.max(np.abs(cr - rc))),
                              value_maxabs=float(np.max(np.abs(v - rv))),
                              months_differing=int(np.sum((cr != rc) | (v != rv))),
                              value_maxrel=float(np.max(np.abs(v - rv) / np.abs(rv))), **tm)
    res = dict(form=form, kind=kind, n=n, **out,
               note='max abs difference of (cash in reporting currency, value) by month against '
                    'ref.py (f8 table host); run0 first run on the path, run1 a repeat (new item)')
    (HERE / 'results' / (f'check_{form}_{kind}_{n}.json' if kind != 'cy' or TAG == 'base'
                          else f'check_{form}_{kind}_{n}_c2.json')).write_text(json.dumps(res, indent=1))
    print(json.dumps(dict(form=form, kind=kind, n=n, **out)))
    return out


def timing(form, kind, n, reps=4):
    load_avg = os.getloadavg()
    m, tb, t_path, _ = load(form, kind, n)
    runs = []
    for r in range(1 + reps):
        s, cr, v, tm = one(m, r)
        tm['run'] = 'first' if r == 0 else 'repeat'
        tm['end_value'] = float(v[-1])
        runs.append(tm)
    res = dict(form=form, kind=kind, n=n, build=TAG, loadavg_start=load_avg, path_s=t_path, runs=runs,
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               table_bytes=tb.table_bytes(), n_valued=tb.n_valued)
    with open(HERE / 'results' / 'time.jsonl', 'a') as f:
        f.write(json.dumps(res) + '\n')
    print(json.dumps(dict(form=form, kind=kind, n=n, first=round(runs[0]['wall_s'], 4),
                          repeat=[round(x['wall_s'], 4) for x in runs[1:]],
                          rss=round(res['maxrss_mb'])), default=float))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'check':
        check(a[1], a[2], int(a[3]))
    elif a[0] == 'time':
        timing(a[1], a[2], int(a[3]), int(a[4]) if len(a) > 4 else 4)
