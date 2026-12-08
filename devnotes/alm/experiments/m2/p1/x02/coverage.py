"""X2: item-by-item coverage on the step harness.

usage: /root/.venv-alm/bin/python coverage.py RUN [RUN ...]   (RUN: 0, 2, run3, run4, runberm, run2x, runenc)

For each capture: (a) what the Milestone I run exercises, counted from its monthly record;
(b) the step in strategy mode (the strategy decides; funding, reinvestment, merging, haircuts are
the step's) compared month by month (cash, units, collateral, value, plans) and, beyond the
identity check, (c) the decision records (buffer before and after, floor, offered candidates,
liquidity after the decision, reinvestment sold), the read-backs shortfall and limit breaches,
and the captured DecisionInputs (decisions 11, 299, 587 of runs 0 and 2), field by field.
Writes results/coverage_<RUN>.json.
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[3] / 'm2'))
sys.path.insert(0, str(HERE.parent / 'x01'))
import env  # noqa: E402
env.setup()
import compare  # noqa: E402
import decide  # noqa: E402
import outputs  # noqa: E402
import pathdata  # noqa: E402
import step as st  # noqa: E402
from identity import setup_run  # noqa: E402


def exercised(cap):
    M = cap.monthly
    rs = cap.run_spec
    sp, par = rs['spec'], rs['strategy_params']
    meth = {}
    for t in M:
        meth[M[t]['plan']['method']] = meth.get(M[t]['plan']['method'], 0) + 1
    n = lambda f: int(sum(1 for t in M if f(M[t])))   # noqa: E731
    return dict(
        months=len(M), plan_methods=meth,
        receipts_haircut_months=n(lambda m: np.any(m['receipts_haircut'] != 0)),
        sale_haircut_months=n(lambda m: np.any(m['haircut'] != 0)),
        funding_months=n(lambda m: m['plan']['method'] == 'fund'),
        funding_after_decision=n(lambda m: m['plan']['method'].endswith('+fund')),
        reinvest_buy_months=n(lambda m: m['plan']['method'] == 'reinvest' and len(m['plan']['buy_rows'])),
        merge_months=n(lambda m: bool(m['merge_ids'])),
        sweep_months=n(lambda m: np.any(m['sweep'] != 0)),
        vm_months=n(lambda m: np.any(m['vm'] != 0)),
        encumbered_months=n(lambda m: bool(m['enc'])),
        shortfall_months=int(sum(1 for r in cap.month_rows if r['shortfall'] > 0)),
        limit_breach_months=int(sum(1 for r in cap.month_rows if r['limit_breaches'])),
        matured_drop_months=_matured(cap)[0], matured_rows=_matured(cap)[1],
        sale_mode=par.get('sale_mode'), operating_base=par.get('operating_base'),
        buffer_use=par.get('buffer_use'), buffer_method=par.get('buffer_method'),
        buffer_mode=par.get('buffer_mode'), between=par.get('between'),
        merge=repr(sp.merge), haircuts=None if sp.haircuts is None else sp.haircuts.clock,
        opening=type(sp.opening).__name__, strategy=rs['strategy_kind'],
        reproducibility=par.get('reproducibility', 'fast'))


def _matured(cap):
    """(months, rows) where a held row falls to zero units with no trade on it: the package
    matured and ``pf.apply`` dropped it (item 18)."""
    months = rows = 0
    prev = cap.opening['q']
    for t in sorted(cap.monthly):
        q, dq = cap.monthly[t]['q'], cap.monthly[t]['dq']
        k = 0
        for d, u in prev.items():
            if d in q and len(q[d]) == len(u):
                z = (u != 0) & (q[d] == 0)
                if d in dq:
                    z &= np.asarray(dq[d]) == 0
                k += int(z.sum())
            elif d not in q and d not in dq:
                k += int((u != 0).sum())
        months += bool(k)
        rows += k
        prev = q
    return months, rows


def _arrcmp(a, b):
    a = np.asarray(a)
    b = np.asarray(b)
    if a.shape != b.shape:
        return f'shape {a.shape} vs {b.shape}'
    if a.dtype.kind in 'fc':
        both_nan = np.isnan(a) & np.isnan(b)
        d = np.where(both_nan, 0.0, np.abs(a - b))
        return float(np.max(d / np.maximum(1.0, np.abs(np.where(both_nan, 0.0, b))))) if d.size else 0.0
    return 0.0 if np.array_equal(a, b) else 'differ'


def inputs_cmp(mine, ref):
    out = {}
    for k in ('as_of', 'cash', 'fx', 'liab_value_ccy', 'liab_kr', 'liab_lad', 'floor', 'buffer',
              'window', 'collateral_received'):
        a, b = getattr(mine, k), getattr(ref, k)
        out[k] = None if a is None and b is None else _arrcmp(a, b)
    for side in ('held', 'cand'):
        A, B = getattr(mine, side), getattr(ref, side)
        worst = 0.0
        bad = []
        for k, v in vars(B).items():
            if isinstance(v, np.ndarray):
                r = _arrcmp(getattr(A, k), v)
                if isinstance(r, str):
                    bad.append((k, r))
                else:
                    worst = max(worst, r)
        out[side] = dict(worst_rel=worst, differing=bad)
    return out


def main():
    if sys.argv[1] == '--exercised-only':    # recount (a) into existing results files
        for run in sys.argv[2:]:
            out = HERE / 'results' / f'coverage_{run}.json'
            d = json.loads(out.read_text())
            d['exercised'] = exercised(pathdata.Capture(env.CAPTURE, int(run) if run.isdigit() else run))
            out.write_text(json.dumps(d, indent=1, default=float))
            print(run, d['exercised']['matured_drop_months'], d['exercised']['matured_rows'])
        return
    for run in sys.argv[1:]:
        run = int(run) if run.isdigit() else run
        path, spec, S, P, _ = setup_run(env.CAPTURE, run, 'strategy')
        cap = path.cap
        di = cap.decision_inputs
        strat = decide.Deciding(S, trial=int(cap.manifest['run']), check_buffer_after=True,
                                keep_inputs=tuple(di))
        lims, codes = P.param('limits'), path.codes

        def emit(M):
            e = st.emit_full(M)
            f = path.fxv[M.t]
            e['shortfall'] = outputs.shortfall(M, f)
            e['limit_breaches'] = outputs.limit_breaches(M, M.books, f, lims, codes)
            return e
        P.emit = emit
        c0, _ = st.opening_carry(path, spec, P)
        mis = [path.month_inputs(t, spec) for t in cap.months]
        _, em, _ = st.run_loop(c0, mis, P, strat)
        summ, _ = compare.compare(cap, em)
        rows = {r['t']: r for r in cap.month_rows}
        sf = max(abs(e['shortfall'] - rows[e['t']]['shortfall']) / max(1.0, abs(rows[e['t']]['shortfall']))
                 for e in em)
        lb_keys = sum(1 for e in em if set(e['limit_breaches']) != set(rows[e['t']]['limit_breaches']))
        lb_val = max([abs(v - rows[e['t']]['limit_breaches'][k]) for e in em
                      for k, v in e['limit_breaches'].items() if k in rows[e['t']]['limit_breaches']]
                     or [0.0])
        drec = {}
        for t, rec in strat.records.items():
            ref = cap.monthly[t]['decision_record']
            for k in ('buffer', 'floor', 'n_offered', 'liquidity_after_decision', 'buffer_after',
                      'reinvest_sold'):
                if k in rec:
                    d = abs(rec[k] - ref[k]) / max(1.0, abs(ref[k]))
                    drec[k] = max(drec.get(k, 0.0), d)
        icmp = {int(t): inputs_cmp(strat.inputs[t], di[t]) for t in di if t in strat.inputs}
        res = dict(run=str(run), exercised=exercised(cap), identity=summ,
                   shortfall_worst_rel=sf, limit_breach_key_mismatch_months=lb_keys,
                   limit_breach_share_worst_abs=lb_val, decision_records_worst_rel=drec,
                   n_decisions=len(strat.records), decision_inputs=icmp)
        out = HERE / 'results' / f'coverage_{run}.json'
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(res, indent=1, default=float))
        print(json.dumps(dict(run=str(run), worst=summ['worst'], plan_mismatch=summ['n_plan_mismatch'],
                              shortfall=sf, lb=(lb_keys, lb_val), drec=drec,
                              inputs={t: (v['held']['worst_rel'], v['cand']['worst_rel'],
                                          v['held']['differing'], v['cand']['differing'])
                                      for t, v in icmp.items()}), default=float))


if __name__ == '__main__':
    main()
