"""X1 addendum (coordinator, after the platform spike): A2w under PC1's conditions -- the carry
an object value, decisions in their own Cell (``m2/a2w.py``), checkpoints chosen from the
carry's size -- in exported and compiled form, strategy mode (decisions solved in the run).

usage:
  python a2w_run.py build DIR                           exports DIR/<VARIANT>_nomx
  python a2w_run.py run DIR RUN VARIANT RUNTIME [--months N]
  python a2w_run.py carry RUN                           marginal memory of one kept carry
VARIANT: A2S (plain loop, reference) | W1 (window 1, no checkpoint) | E12 | E60 (window 1, every 12th / 60th month kept) |
         INL (decision inside the windowed formula, every 12th kept: PC1's hazard)
RUNTIME: exported | compiled (DIR/cy/<VARIANT>_nomx_cy) | component (PC2: that package as a
         modelx_cython Component stepped from a plain loop)
Environment: PYTHONPATH=/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-mxcy:/root/alm_build/core1/pkg

run: forward pass over N months (state(t) in order), each month's carry digested (cash,
collateral, units, cohorts); then re-reads of dropped months (fixed list + 40 random) compared
with the forward digests, solves counted before and after (the strategy's decide calls).
Month inputs streamed (context dropped after each month), pools attached before. One JSON
line to results/a2w.jsonl.
"""
import hashlib
import importlib
import json
import os
import random
import resource
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import a2w  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter
VARIANTS = {'W1': dict(window=1), 'E12': dict(window=1, every=12),
            'E60': dict(window=1, every=60), 'INL': dict(window=1, every=12, inline_=True)}


def rss_mb():
    with open('/proc/self/status') as f:
        for line in f:
            if line.startswith('VmRSS'):
                return int(line.split()[1]) / 1024


def digest(c):
    h = hashlib.sha256()
    h.update(np.ascontiguousarray(c.cash).tobytes())
    h.update(np.ascontiguousarray(c.coll).tobytes())
    for d in sorted(c.qty):
        h.update(str(d).encode())
        h.update(np.ascontiguousarray(c.qty[d]).tobytes())
    return h.hexdigest()


class Counting:
    def __init__(self, S):
        self.S = S
        self.n = 0

    def decide(self, *a, **k):
        self.n += 1
        return self.S.decide(*a, **k)

    def __getattr__(self, k):
        return getattr(self.S, k)


def main():
    a = sys.argv[1:]
    if a[0] == 'build':
        d = Path(a[1])
        d.mkdir(parents=True, exist_ok=True)
        for v, kw in VARIANTS.items():
            m = a2w.build(v, **kw)
            m.export(str(d / f'{v}_nomx'))
            m.close()
            print('exported', d / f'{v}_nomx')
        return
    if a[0] == 'carry':
        return carry_size(a[1])
    d = Path(a[1])
    run = int(a[2]) if a[2].isdigit() else a[2]
    var, runtime = a[3], a[4]
    N = int(a[a.index('--months') + 1]) if '--months' in a else 600
    sys.setrecursionlimit(20000)
    load = os.getloadavg()
    path, spec, S, P, _ = setup_run(env.CAPTURE, run, 'strategy')
    import decide
    CS = Counting(S)
    P = st.make_policies(path, spec, S.params, CS, trial=P.trial)
    import reinvest
    P.reinvest_policy = reinvest.reinvest
    P.emit = st.emit_none
    strat = decide.Deciding(CS, trial=P.trial)
    months = list(path.cap.months)[:N]
    for dm in path.cap.manifest['decisions']:
        if dm <= months[-1]:
            path.pool(dm)
    c0, _ = st.opening_carry(path, spec, P)
    if var == 'A2S':                    # the plain loop, for reference (same inputs)
        rss0 = rss_mb()
        t0 = _pc()
        c = c0
        for t in months:
            c, _ = a2w.inline(c, t, None, path, spec, P, strat)
            digest(c)
        res = dict(run=run, variant=var, runtime='plain', months=N, loadavg_start=load,
                   forward_s=_pc() - t0, solves_forward=CS.n, rss_before_mb=rss0,
                   rss_after_forward_mb=rss_mb(),
                   maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
        with open(HERE / 'results' / 'a2w.jsonl', 'a') as f:
            f.write(json.dumps(res) + '\n')
        print(json.dumps(res))
        return
    pkg = f'{var}_nomx' + ('_cy' if runtime in ('compiled', 'component') else '')
    sys.path.insert(0, str((d / ('cy' if runtime in ('compiled', 'component') else '.')).resolve()))
    if runtime == 'component':      # PC2: the compiled block stepped from a plain loop
        from modelx_cython.component import Component
        comp = Component(pkg, 'Run', dict(c0=c0, MIS=None, path=path, spec=spec, P=P,
                                          strat=strat, v0=int(spec.v0)), {}, ('state',))
        sp = comp.space
        rss0 = rss_mb()
        t0 = _pc()
        dig = {}
        for t in months:
            dig[t] = digest(comp.step(t)[0][0])
        t_fwd = _pc() - t0
        ref = path.cap.monthly[months[-1]]
        c = sp.state(months[-1])[0]
        eq = bool(np.array_equal(c.cash, ref['cash']) and set(c.qty) == set(ref['q'])
                  and all(np.array_equal(c.qty[k], ref['q'][k]) for k in ref['q']))
        n = 20000
        t1 = _pc()
        for _ in range(n):
            comp.step(months[-1])
        per_call = (_pc() - t1) / n
        t1 = _pc()
        for _ in range(n):
            sp.state(months[-1])
        per_read = (_pc() - t1) / n
        res = dict(run=run, variant=var, runtime=runtime, months=N, loadavg_start=load,
                   forward_s=t_fwd, solves_forward=CS.n, rss_before_mb=rss0,
                   equal_to_capture=eq, component_step_us=per_call * 1e6, cached_read_us=per_read * 1e6,
                   maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
        with open(HERE / 'results' / 'a2w.jsonl', 'a') as f:
            f.write(json.dumps(res) + '\n')
        print(json.dumps(res))
        return
    model = importlib.import_module(pkg).mx_model
    sp = model.Run
    a2w.bind(sp, c0, None, path, spec, P, strat)
    rss0 = rss_mb()
    t0 = _pc()
    dig = {}
    for t in months:
        dig[t] = digest(sp.state(t)[0])
    t_fwd = _pc() - t0
    rss_fwd = rss_mb()
    ref = path.cap.monthly[months[-1]]
    c = sp.state(months[-1])[0]
    eq = bool(np.array_equal(c.cash, ref['cash']) and set(c.qty) == set(ref['q'])
              and all(np.array_equal(c.qty[k], ref['q'][k]) for k in ref['q']))
    solves0 = CS.n
    fixed = [m for m in (1, 5, 11, 12, 13, 59, 61, 119, 299, 301, 587, months[-2]) if m <= months[-1]]
    rnd = random.Random(7).sample(months[:-1], min(40, len(months) - 1))
    mism = []
    t1 = _pc()
    for t in fixed + rnd:
        if digest(sp.state(t)[0]) != dig[t]:
            mism.append(t)
    t_reread = _pc() - t1
    kept = getattr(sp, '_v_state', None)
    res = dict(run=run, variant=var, runtime=runtime, months=N, loadavg_start=load,
               forward_s=t_fwd, rereads=len(fixed) + len(rnd), reread_s=t_reread,
               reread_mismatch=len(mism), mismatch_months=sorted(set(mism))[:20],
               solves_forward=solves0, solves_after_rereads=CS.n,
               equal_to_capture=eq, rss_before_mb=rss0, rss_after_forward_mb=rss_fwd,
               rss_end_mb=rss_mb(),
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
               kept_states=(len([k for k in kept if k is not None]) if kept is not None else None))
    with open(HERE / 'results' / 'a2w.jsonl', 'a') as f:
        f.write(json.dumps(res) + '\n')
    print(json.dumps(res))


def carry_size(run):
    """What a kept carry adds: the carries of an A2s run kept at every month (tracemalloc of
    the loop with every carry retained minus with none), and one carry pickled."""
    import pickle
    import tracemalloc
    run = int(run) if run.isdigit() else run
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'strategy')
    P.emit = st.emit_none
    months = list(path.cap.months)

    def stream():
        for t in months:
            yield path.month_inputs(t, spec)
            path._ctx.pop(t, None)
    for dm in path.cap.manifest['decisions']:
        path.pool(dm)
    out = {}
    for keep_all in (False, True):
        path2, spec2, S2, P2, strat2 = setup_run(env.CAPTURE, run, 'strategy')
        P2.emit = st.emit_none
        for dm in path2.cap.manifest['decisions']:
            path2.pool(dm)
        c0, _ = st.opening_carry(path2, spec2, P2)

        def stream2():
            for t in months:
                yield path2.month_inputs(t, spec2)
                path2._ctx.pop(t, None)
        tracemalloc.start()
        base = tracemalloc.get_traced_memory()[0]
        _, _, cps = st.run_loop(c0, stream2(), P2, strat2, keep=lambda t, em: None,
                                checkpoints=months if keep_all else ())
        cur = tracemalloc.get_traced_memory()[0]
        tracemalloc.stop()
        out['all_kept' if keep_all else 'none_kept'] = (cur - base) / 2**20
        if keep_all:
            last = cps[months[-1]]
            out['pickled_carry_mb'] = len(pickle.dumps(last, protocol=5)) / 2**20
            mid = cps[months[len(months) // 2]]
            out['pickled_carry_mid_mb'] = len(pickle.dumps(mid, protocol=5)) / 2**20
    out['per_kept_carry_mb'] = (out['all_kept'] - out['none_kept']) / len(months)
    out['run'] = run
    with open(HERE / 'results' / 'a2w_carry.json', 'w') as f:
        json.dump(out, f, indent=1)
    print(json.dumps(out))


if __name__ == '__main__':
    main()
