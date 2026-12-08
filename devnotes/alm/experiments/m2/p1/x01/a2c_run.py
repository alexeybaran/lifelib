"""X1, loop placements A2c (one Cell per month) and A2w (A2c with a retention window of 1),
live / exported / compiled, against A2s, on W1 runs 0 and 2 (captured plans replayed).

usage:
  python a2c_run.py build DIR                       live models -> DIR/A2c_nomx, DIR/A2w_nomx
  python a2c_run.py run DIR RUN PLACEMENT RUNTIME [--months N] [--prebuilt]
      PLACEMENT: a2s | a2c | a2w;  RUNTIME: live | exported | compiled (a2s: plain)
Appends one JSON line to results/a2c.jsonl.  Environment (modelx fork with the retention
window, modelx-cython fork): PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:
/root/alm_build/core1/pkg.  Compiled packages: DIR/cy/A2c_nomx_cy, DIR/cy/A2w_nomx_cy.

The clock covers months v0 .. v0+N-1, run forward (``state(t)`` for t in order, so no deep
recursion); month inputs are built in the loop and the context dropped after (``--prebuilt``:
built before the clock and kept). Pools are attached before the clock. Checks: the final carry
equals the capture's month N-1 (cash, collateral, units) bit for bit; peak RSS; whether month
N-2's state is still cached (A2c keeps every month, A2w only the latest).
"""
import importlib
import json
import os
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import a2c  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter


def rss_mb():
    with open('/proc/self/status') as f:
        for line in f:
            if line.startswith('VmRSS'):
                return int(line.split()[1]) / 1024
    return None


def main():
    a = sys.argv[1:]
    d = Path(a[1])
    if a[0] == 'build':
        d.mkdir(parents=True, exist_ok=True)
        for name, w in (('A2c', None), ('A2w', 1)):
            m = a2c.build(name, w)
            m.export(str(d / f'{name}_nomx'))
            m.close()
            print('exported', d / f'{name}_nomx')
        return
    run = int(a[2]) if a[2].isdigit() else a[2]
    place, runtime = a[3], a[4]
    N = int(a[a.index('--months') + 1]) if '--months' in a else 600
    prebuilt = '--prebuilt' in a
    load = os.getloadavg()
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'replay')
    months = list(path.cap.months)[:N]
    for dm in path.cap.manifest['decisions']:
        if dm < months[-1] + 1:
            path.pool(dm)
    P.emit = st.emit_none
    c0, _ = st.opening_carry(path, spec, P)
    mis = [path.month_inputs(t, spec) for t in months] if prebuilt else None
    rss0 = rss_mb()
    t0 = _pc()
    if place == 'a2s':
        model = None
        c = c0
        for t in months:
            c, _ = a2c.advance(c, t, mis, path, spec, P, strat)
        t_load = 0.0
        t1 = t0
    else:
        name = 'A2c' if place == 'a2c' else 'A2w'
        if runtime == 'live':
            model = a2c.build(name, 1 if place == 'a2w' else None)
        else:
            pkg = f'{name}_nomx' + ('_cy' if runtime == 'compiled' else '')
            sys.path.insert(0, str((d / ('cy' if runtime == 'compiled' else '.')).resolve()))
            model = importlib.import_module(pkg).mx_model
        sp = model.Run
        a2c.bind(sp, c0, mis, path, spec, P, strat)
        t1 = _pc()
        t_load = t1 - t0
        for t in months:
            r = sp.state(t)
        c = r[0]
    t_loop = _pc() - t1
    ref = path.cap.monthly[months[-1]]
    eq = dict(cash=bool(np.array_equal(c.cash, ref['cash'])),
              coll=bool(np.array_equal(c.coll, ref['coll'])),
              units=bool(set(c.qty) == set(ref['q']) and
                         all(np.array_equal(c.qty[k], ref['q'][k]) for k in ref['q'])))
    kept_prev = None
    if model is not None:
        if runtime == 'live':
            keys = set(dict(sp.state.items()))
        else:
            keys = set(getattr(sp, '_v_state', None) or {})   # exported; compiled: not visible
        if runtime == 'live' or hasattr(sp, '_v_state'):
            kept_prev = months[-2] in keys or (months[-2],) in keys
            res_cached = len([k for k in keys if k is not None])
        else:
            res_cached = None
    else:
        res_cached = None
    res = dict(run=run, placement=place, runtime=runtime, months=N, prebuilt=prebuilt,
               loadavg_start=load, load_s=t_load, loop_s=t_loop,
               rss_before_mb=rss0, rss_after_mb=rss_mb(),
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               equal_to_capture=eq, prev_month_kept=kept_prev,
               months_cached=res_cached)
    with open(HERE / 'results' / 'a2c.jsonl', 'a') as f:
        f.write(json.dumps(res) + '\n')
    print(json.dumps(res))


if __name__ == '__main__':
    main()
