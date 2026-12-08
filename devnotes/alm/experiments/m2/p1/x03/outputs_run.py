"""X3: outputs at portfolio, class, cohort and instrument level, in memory and streamed.

usage:
  quiet-run taskset -c 3 python outputs_run.py RUN LEVEL SINK --time       one line to results/timing.jsonl
  python outputs_run.py RUN LEVEL SINK --memory N                          one line to results/memory.jsonl
  python outputs_run.py RUN --check                                        results/check_<RUN>.json
LEVEL: none | portfolio | class | cohort | instrument;  SINK: memory | stream

--time    X1-SPEC §6 protocol (replay, contexts and pools built before the clock); the loop
          time and the reducer's own time (accumulated around each call).
--memory  streamed month inputs (as x01/memory_a2s.py), N months; tracemalloc peak of the
          loop, what the output retains, bytes streamed.
--check   one run keeping instrument, class, portfolio and cohort level at once: instrument rows
          summed by (class, currency) equal the class level, class level summed equals the
          portfolio level and the cohort level, and value + cash - collateral equals the step's
          value, each to T-1 (relative to the month's balance: gross value + |cash|).
"""
import json
import os
import resource
import sys
import time
import tracemalloc
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import outputs  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter
SCRATCH = Path('/root/alm_build/m2/a2/x03')


def classes_of(path):
    s = {c.get('sector') for c in path.cap.universe['opening_book'].contracts}
    for k, p in path.cap.pools.items():
        if isinstance(k, int):
            s |= {c.get('sector') for c in p['book'].contracts}
    return tuple(sorted(x for x in s if x is not None))


class Timed:
    def __init__(self, f):
        self.f = f
        self.t = 0.0

    def __call__(self, M):
        t0 = _pc()
        r = self.f(M)
        self.t += _pc() - t0
        return r


def make_reducer(path, level, sink, tag):
    fs = None
    if sink == 'stream':
        SCRATCH.mkdir(parents=True, exist_ok=True)
        fs = outputs.FileSink(SCRATCH / f'{tag}_{level}.bin')
    R = outputs.Reducer(level, path.C, classes_of(path), sink=fs, open_cost=open_cost(path))
    return R, fs


def open_cost(path):
    spec = path.cap.run_spec['spec']
    return np.asarray(st.kvalues(path.opening_book(), path.ctx(spec.v0 - 1)).pv)


def out_bytes(R):
    n = 0
    for rec in R.out or ():
        for v in rec.values():
            if isinstance(v, np.ndarray):
                n += v.nbytes
            elif isinstance(v, dict):
                n += sum(x.nbytes for x in v.values())
    return n


def main():
    a = sys.argv[1:]
    run = int(a[0]) if a[0].isdigit() else a[0]
    load = os.getloadavg()
    if '--check' in a:
        return check(run)
    level, sink = a[1], a[2]
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'replay')
    months = list(path.cap.months)
    if '--time' in a:
        mis = [path.month_inputs(t, spec) for t in months]
        for dm in path.cap.manifest['decisions']:
            path.pool(dm)
        R, fs = make_reducer(path, level, sink, f'time_{run}')
        P.emit = Timed(R) if level != 'none' else st.emit_none
        c0, _ = st.opening_carry(path, spec, P)
        st.KERNEL.reset()
        st.KERNEL.timing = False
        t0 = _pc()
        st.run_loop(c0, mis, P, strat, keep=lambda t, em: None)
        loop = _pc() - t0
        if fs:
            fs.close()
        res = dict(run=run, level=level, sink=sink, loop_s=loop,
                   reducer_s=P.emit.t if level != 'none' else 0.0,
                   out_bytes=(fs.bytes if fs else out_bytes(R)), loadavg_start=load)
        with open(HERE / 'results' / 'timing.jsonl', 'a') as f:
            f.write(json.dumps(res) + '\n')
        print(json.dumps(res))
        return
    N = int(a[a.index('--memory') + 1])
    months = months[:N]

    def stream():
        for t in months:
            yield path.month_inputs(t, spec)
            path._ctx.pop(t, None)
    for dm in path.cap.manifest['decisions']:
        if dm in set(months):
            path.pool(dm)
    R, fs = make_reducer(path, level, sink, f'mem_{run}_{N}')
    P.emit = R if level != 'none' else st.emit_none
    c0, _ = st.opening_carry(path, spec, P)
    tracemalloc.start()
    base = tracemalloc.get_traced_memory()[0]
    st.run_loop(c0, stream(), P, strat, keep=lambda t, em: None)
    cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    if fs:
        fs.close()
    res = dict(run=run, level=level, sink=sink, months=N, loop_peak_mb=(peak - base) / 2**20,
               end_retained_mb=(cur - base) / 2**20,
               out_mb=(fs.bytes if fs else out_bytes(R)) / 2**20,
               maxrss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
    with open(HERE / 'results' / 'memory.jsonl', 'a') as f:
        f.write(json.dumps(res) + '\n')
    print(json.dumps(res))


def check(run):
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'replay')
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    fx = {mi.t: mi.fxv for mi in mis}
    cls = classes_of(path)
    oc = open_cost(path)
    Rs = {lv: outputs.Reducer(lv, path.C, cls, open_cost=oc) for lv in ('instrument', 'class', 'portfolio', 'cohort')}
    keys = {}

    def emit(M):
        for R in Rs.values():
            R(M)
        # per held row its (class, ccy) key, for regrouping the instrument level
        keys[M.t] = np.concatenate([Rs['class'].keys(M.books[d])[0][np.flatnonzero(u)]
                                    for d, u in M.qty.items()]) if M.qty else np.zeros(0, int)
        return None
    P.emit = emit
    c0, _ = st.opening_carry(path, spec, P)
    st.run_loop(c0, mis, P, strat, keep=lambda t, em: None)
    K, C1 = Rs['class'].K, path.C + 1
    worst = dict(instrument_vs_class=0.0, class_vs_portfolio=0.0, cohort_vs_portfolio=0.0,
                 value_identity=0.0)
    def upd(k, v):
        worst[k] = float('inf') if v != v else max(worst[k], v)
    for ri, rc, rp, rh in zip(*(Rs[k].out for k in ('instrument', 'class', 'portfolio', 'cohort'))):
        t = ri['t']
        f = fx[t]
        bal = float(np.abs(rc['by'][1]).sum() + np.abs(rc['cash'] @ f))
        m = ri.get('m', np.zeros((len(outputs.MEASURES), 0)))
        g = np.stack([np.bincount(keys[t], m[i], minlength=K * C1) for i in range(m.shape[0])])
        cl = rc['by'].reshape(len(outputs.MEASURES), K * C1)
        upd('instrument_vs_class', float(np.max(np.abs(g[1:] - cl[1:]))) / bal)
        pc = rc['by'].sum(axis=1)
        upd('class_vs_portfolio', float(np.max(np.abs(pc[1:] - rp['by'][1:]))) / bal)
        hc = sum(rh['by'].values()) if rh['by'] else np.zeros_like(rp['by'])
        upd('cohort_vs_portfolio', float(np.max(np.abs(hc[1:] - rp['by'][1:]))) / bal)
        v = float(rp['by'][1].sum() + rc['cash'] @ f - rc['coll'] @ f)
        upd('value_identity', abs(v - rc['value']) / bal)
    res = dict(run=run, months=len(months), worst_rel=worst,
               note='units (measure 0) are not summed across instruments; book value uses the '
                    'price paid of each lot (pk_cost; opening lots: the opening valuation per unit)')
    (HERE / 'results' / f'check_{run}.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res))


if __name__ == '__main__':
    main()
