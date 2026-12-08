"""X15 (task; PLAN-M2 X6, H4): checkpoint and restart of the carry.

usage: /root/.venv-alm/bin/python checkpoint.py [RUN] [--L 13]        results/<RUN>.json

1. A full run (strategy mode: decisions solved in the run) keeps, per month, the figures
   compared (cash, collateral, value, units ...) and the month's plan; it saves the carry at
   the checkpoint month k (pickle) and the strategy object at k (the optimiser's state:
   'fast' reproducibility carries the LP basis from one decision to the next).
   The period [k+1, k+L] is chosen as the first one around an optimised decision that also
   holds a funding sale and a monthly reinvestment (run4: LP annually + reinvestment).
2. Restarts from the pickled carry, each in the same process, over the period:
   replay      recorded plans at decisions (B3); funding and reinvestment recomputed
   cold        decisions re-solved by a fresh strategy object (no basis: a restart that
               does not keep the solver's state)
   warm        decisions re-solved by the strategy object at k (basis kept): pickled if it
               pickles, else the object of a second run stopped at k (in process)
   Each compared month by month with the full run: worst absolute difference (units, cash,
   value ...) relative to the month's balance, and months differing.
3. Checkpoint size: the carry pickled whole; its parts (books, receipts tables, the rest);
   the strategy object pickled.  Time: the restart of the period against the full run.
"""
import copy
import json
import pickle
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import numpy as np  # noqa: E402
import decide  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402

_pc = time.perf_counter
FIELDS = ('cash', 'coll', 'value', 'value_pre', 'cash_floor', 'funding_need', 'receipts')


def bases(v, where='S', d=0, seen=None, out=None):
    """Solver bases (HighsBasis) reachable from v: [(where, columns, rows)]."""
    seen = set() if seen is None else seen
    out = [] if out is None else out
    if id(v) in seen or d > 12:
        return out
    seen.add(id(v))
    if type(v).__name__ == 'HighsBasis':
        out.append((where, len(v.col_status), len(v.row_status)))
        return out
    if isinstance(v, (str, bytes, int, float)) or type(v).__module__ == 'numpy':
        return out
    if isinstance(v, dict):
        it = [(repr(k)[:20], x) for k, x in v.items()]
    elif isinstance(v, (list, tuple)):
        it = [(f'[{i}]', x) for i, x in enumerate(v)]
    elif hasattr(v, '__dict__') and not callable(v):
        it = list(vars(v).items())
    else:
        it = [(a, getattr(v, a, None)) for a in getattr(type(v), '__slots__', ())]
    for k, x in it:
        bases(x, f'{where}.{k}', d + 1, seen, out)
    return out


def emit(M):
    d = {k: np.array(getattr(M, k)) for k in FIELDS}
    d['q'] = {k: np.array(v) for k, v in M.qty.items()}
    d['t'] = M.t
    d['method'] = M.plan.method
    d['plan'] = M.plan
    d['bal'] = float(abs(M.value)) if M.value == M.value else 1.0
    return d


def diff(a, b):
    worst, months = 0.0, 0
    for x, y in zip(a, b):
        w = 0.0
        for k in FIELDS:
            u, v = np.asarray(x[k], float), np.asarray(y[k], float)
            m = np.abs(u - v)
            m = m[~(np.isnan(u) & np.isnan(v))]
            if m.size:
                w = max(w, float(m.max()) / max(1.0, x['bal']))
        if set(x['q']) != set(y['q']):
            w = float('inf')
        else:
            for d in x['q']:
                if len(x['q'][d]):
                    w = max(w, float(np.max(np.abs(x['q'][d] - y['q'][d])))
                            / max(1.0, float(np.max(np.abs(x['q'][d])))))
        worst = max(worst, w)
        months += w != 0.0
    return worst, months


def main():
    a = sys.argv[1:]
    run = a[0] if a and not a[0].startswith('--') else 'run4'
    run = int(run) if str(run).isdigit() else run
    L = int(a[a.index('--L') + 1]) if '--L' in a else 13
    path, spec, S, P, strat = setup_run(env.CAPTURE, run, 'strategy')
    run_id = int(path.cap.manifest['run'])
    months = list(path.cap.months)
    mis = [path.month_inputs(t, spec) for t in months]
    P.emit = emit
    first_policy = P.reinvest_policy
    # -- 1. full run, recording methods; carries kept to pick the period ------------------
    c0, _ = st.opening_carry(path, spec, P)
    snaps = {}
    out = []
    snap_err = []
    attr_bytes = {}
    k_snap = [None]

    def keep(t, em):
        out.append(em)
        if t == k_snap[0]:
            try:
                snaps[t] = pickle.dumps(strat.S, protocol=5)
            except Exception as e:      # the solver's state may not pickle
                snap_err.append(f'{type(e).__name__}: {e}')
                for a, v in vars(strat.S).items():   # which attributes do not pickle, sizes
                    try:
                        attr_bytes[a] = len(pickle.dumps(v, protocol=5))
                    except Exception as e2:
                        attr_bytes[a] = f'{type(e2).__name__}: {e2}'
                try:
                    copy.deepcopy(strat.S)
                except Exception as e3:
                    snap_err.append(f'deepcopy: {type(e3).__name__}: {e3}')
                # the warm basis's size as status arrays (int8 per column and row)
                attr_bytes['solver_bases'] = [(w, nc, nr, nc + nr) for w, nc, nr in bases(strat.S)]
    t0 = _pc()
    carry, _, cps = st.run_loop(c0, mis, P, strat, keep=keep, checkpoints=months)
    t_full = _pc() - t0
    meth = {e['t']: e['method'] for e in out}
    period = None
    for dm in path.cap.manifest['decisions']:
        for k in range(max(months[0], dm - L + 1), dm):
            ts = range(k + 1, k + L + 1)
            ms = {meth.get(t) for t in ts}
            if dm in ts and 'fund' in ms and 'reinvest' in ms:
                period = (k, list(ts))
                break
        if period:
            break
    if period is None:
        raise SystemExit(f'no period of {L} months with a decision, a funding sale and a '
                         f'reinvestment; methods seen: {sorted(set(map(str, meth.values())))}')
    k, ts = period
    # the same run again, pickling the strategy object at k (the solver's state at k)
    first = out
    out = []
    k_snap[0] = k
    S_b = st.strategy_object(path, spec)
    P = st.make_policies(path, spec, S_b.params, S_b, trial=run_id, emit=emit)
    P.reinvest_policy = first_policy
    strat = decide.Deciding(S_b, trial=run_id)
    c0, _ = st.opening_carry(path, spec, P)
    st.run_loop(c0, [mi for mi in mis if mi.t <= k], P, strat, keep=keep)   # stops at k
    rerun_equal = diff(first, out)
    if k not in snaps:                  # not picklable: the live object, whose state is k's
        snaps[k] = S_b
    out = first
    ref = [e for e in out if e['t'] in set(ts)]
    ck = cps[k]
    blob = pickle.dumps(ck, protocol=5)
    parts = dict(books=len(pickle.dumps(ck.books, protocol=5)),
                 receipts_tables=len(pickle.dumps(ck.R, protocol=5)))
    thin = copy.copy(ck)
    thin.books, thin.R = {}, {}
    parts['rest'] = len(pickle.dumps(thin, protocol=5))
    plans = {e['t']: e['plan'] for e in ref if e['t'] in set(path.cap.manifest['decisions'])}
    mis_p = [mi for mi in mis if mi.t in set(ts)]
    res = dict(run=run, L=L, checkpoint_month=k, period=[ts[0], ts[-1]],
               methods={t: meth[t] for t in ts}, full_run_s=t_full, second_full_run_vs_first=rerun_equal,
               checkpoint_bytes=len(blob), checkpoint_parts_bytes=parts,
               strategy_bytes=len(snaps[k]) if isinstance(snaps.get(k), bytes) else None,
               strategy_pickle_error=snap_err or None, strategy_attr_bytes=attr_bytes,
               restarts={})
    # -- 2. restarts ----------------------------------------------------------------------
    for how in ('replay', 'cold', 'warm'):
        if how == 'warm' and k not in snaps:
            continue
        c = pickle.loads(blob)
        if how == 'replay':
            s = st.Replay(plans)
            P2 = P
        else:
            S2 = (st.strategy_object(path, spec) if how == 'cold'
                  else pickle.loads(snaps[k]) if isinstance(snaps[k], bytes)
                  else snaps[k])        # warm, in process: the second run's object stopped at k
            P2 = st.make_policies(path, spec, S2.params, S2, trial=run_id, emit=emit)
            P2.reinvest_policy = P.reinvest_policy
            s = decide.Deciding(S2, trial=run_id)
        t0 = _pc()
        _, em, _ = st.run_loop(c, mis_p, P2, s)
        dt = _pc() - t0
        w, m = diff(ref, em)
        res['restarts'][how] = dict(worst_rel=w, months_differing=m, period_s=dt,
                                    share_of_full=dt / t_full)
    (HERE / 'results' / (f'{run}.json' if L == 13 else f'{run}_L{L}.json')).write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, default=str))


if __name__ == '__main__':
    main()
