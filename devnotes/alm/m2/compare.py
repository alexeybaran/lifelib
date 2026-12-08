"""Month-by-month comparison of the step's emitted records with a captured Milestone I run.

Measures (X1-SPEC §6; PLAN §14: T-1 at 1e-12 relative to balance):
  cash_rel     max over currencies |cash - ref| / max(1, max_k |ref_k|)  (model/replay.py's
               "relative to balance")
  cash_gross   max |cash - ref| / gross flows of the month (|cash_pre| + |receipts| + |payment|
               + |trade cash| + |vm| + |sweep|, X1-SPEC §6)
  units_abs    max |q - ref| over every package of every cohort (cohort sets must be equal)
  units_rel    max |q - ref| / max(1, |ref|)
  enc_abs      as units, encumbered
  coll_rel     max |coll - ref| / max(1, max |cash_ref|) (replay's), and coll_mtm: / max(1, sum |mtm|)
  value_rel    |value - ref| / |ref| (ref: month_rows value)
  plan         per month: same (cohort, row) sold and the same pool rows bought; sold units
               relative difference
"""
import numpy as np


def _rel(a, b, s):
    return abs(a - b) / max(s, 1.0)


def compare(cap, emitted, months=None, value_ref=None):
    """``cap``: loader.Capture; ``emitted``: list of emit_full dicts (one per month, in order).
    Returns (summary, per-month list)."""
    M = cap.monthly
    rows = {r['t']: r for r in cap.month_rows}
    worst = {}
    where = {}
    per = []

    def upd(k, x, t):
        if k not in worst or x > worst[k] or x != x:
            worst[k] = x
            where[k] = t

    n_months = 0
    plan_mismatch = []
    cohort_mismatch = []
    for e in emitted:
        t = e['t']
        if months is not None and t not in months:
            continue
        r = M[t]
        n_months += 1
        ref_cash = np.asarray(r['cash'])
        bal = max(1.0, float(np.max(np.abs(ref_cash))))
        dc = float(np.max(np.abs(e['cash'] - ref_cash)))
        gross = (np.abs(r['cash_pre']).sum() + np.abs(r['receipts']).sum()
                 + abs(cap.liabilities['payment'][t]) + np.abs(r['trade_cash_total']).sum()
                 + np.abs(r['vm']).sum() + np.abs(r['sweep']).sum())
        x = dict(t=t, cash_rel=dc / bal, cash_gross=dc / max(gross, 1.0))
        dcol = float(np.max(np.abs(e['coll'] - r['coll'])))
        x['coll_rel'] = dcol / bal
        x['coll_mtm'] = dcol / max(1.0, float(np.abs(r['mtm_post']).sum()))
        # units
        qa, qb = e['q'], r['q']
        if set(qa) != set(qb):
            cohort_mismatch.append((t, sorted(set(qa) ^ set(qb))))
        ua = ur = 0.0
        for d in set(qa) & set(qb):
            dd = np.abs(qa[d] - qb[d])
            if len(dd):
                ua = max(ua, float(dd.max()))
                ur = max(ur, float((dd / np.maximum(1.0, np.abs(qb[d]))).max()))
        x['units_abs'], x['units_rel'] = ua, ur
        ref_v = rows[t]['value'] if value_ref is None else value_ref[t]
        x['value_rel'] = _rel(e['value'], ref_v, abs(ref_v))
        x['value_pre_rel'] = _rel(e['value_pre'], r['value_pre'], abs(r['value_pre']))
        x['floor_rel'] = _rel(e['cash_floor'], r['cash_floor'], abs(r['cash_floor']))
        x['need_rel'] = _rel(e['funding_need'], r['funding_need'], abs(r['cash_floor']))
        x['receipts_rel'] = float(np.max(np.abs(e['receipts'] - r['receipts']))) / bal
        # plans: same rows traded
        p = r['plan']
        same = (np.array_equal(np.asarray(e['sell_cohort']), np.asarray(p['sell_cohort']))
                and np.array_equal(np.asarray(e['sell_row']), np.asarray(p['sell_row']))
                and np.array_equal(np.asarray(e['buy_rows']), np.asarray(p['buy_rows'])))
        if not same:
            plan_mismatch.append(t)
        su = 0.0
        if same and len(p['sell_dq']):
            su = float(np.max(np.abs(e['sell_dq'] - p['sell_dq'])
                              / np.maximum(1.0, np.abs(p['sell_dq']))))
        if same and len(p['buy_units']):
            su = max(su, float(np.max(np.abs(e['buy_units'] - p['buy_units'])
                                      / np.maximum(1.0, np.abs(p['buy_units'])))))
        x['plan_units_rel'] = su
        x['merge_equal'] = tuple(e['merge_ids']) == tuple(r['merge_ids'])
        # encumbrance
        ea, eb = e.get('enc') or {}, r['enc']
        x['enc_abs'] = 0.0 if not (ea or eb) else max(
            float(np.max(np.abs(ea.get(d, 0.0 * eb.get(d, 0)) - eb.get(d, 0.0 * ea.get(d, 0)))))
            if len(np.atleast_1d(ea.get(d, eb.get(d)))) else 0.0 for d in set(ea) | set(eb))
        for k, v in x.items():
            if k not in ('t', 'merge_equal'):
                upd(k, v, t)
        per.append(x)
    summary = dict(months=n_months, worst=worst, worst_month=where,
                   plan_mismatch_months=plan_mismatch[:20], n_plan_mismatch=len(plan_mismatch),
                   cohort_mismatch=cohort_mismatch[:5], n_cohort_mismatch=len(cohort_mismatch),
                   merge_mismatch=[x['t'] for x in per if not x['merge_equal']][:20])
    return summary, per
