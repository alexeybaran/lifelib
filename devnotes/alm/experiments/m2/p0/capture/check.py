"""P0 A3 pass check: Milestone I's independent replay (core/model/replay.py) rebuilds each captured
run from the capture files alone, in a fresh process without modelx; then the checks the replay
does not make, from the same files.

usage: python check.py [ROOT] [RUN ...]      (default /root/alm_build/m2/capture, runs 0 2)
Prints one JSON line per run.  Needs only NumPy (replay.py imports math and numpy).

Checks
  replay     replay.replay(log): closing and every month's cash, units, collateral against the
             model's (its own tolerances: none; we report the numbers), opening value, no short
             cash-instrument holding, no sale of more than the free units.
  value      every month: cash . fxv + sum_d q_d . pv_d - sum coll . fxv from the captured state
             and unit values, against month_row['value'] (what the replay does not check:
             cash-instrument values are not in its scope).
  mtm        every month: the derivative MTM per netting set after the trades, recomputed from
             units, package ratios, captured leg values and FX (replay's own formula) against
             the model's mtm(t, True).
  floor      every month: operating base = cash_pre . fxv - coll_pre . fxv + sum q(t-1) . pv(t);
             cash floor = max(min_cash, operating_cash x base); liquidity before trades =
             mh.liquidity(cash_call); funding need = floor - liquidity (buffer_use 'cash')
             against the captured Cells.
  rows       month_row cash / coll / receipts / liab_payment against the captured monthly
             record (the read-back is the same calculation; equal bit for bit expected).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import loader  # noqa: E402

M1_CORE = Path('/home/user/alm_build/integ/devnotes/alm/core')


def import_replay():
    """core/model/replay.py of the Milestone I tree, imported by file (no package import)."""
    import importlib.util
    p = M1_CORE / 'model' / 'replay.py'
    spec = importlib.util.spec_from_file_location('m1_replay', p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, str(p)


def liquidity(cash, fxv, rep, fx_cost):
    """model/helpers.py ``liquidity``, restated."""
    tot = float(cash[rep])
    for k in range(len(cash)):
        if k != rep:
            x = cash[k] * fxv[k]
            tot += x * (1.0 - fx_cost) if x > 0 else x * (1.0 + fx_cost)
    return tot


def rel(a, b, scale):
    return abs(a - b) / max(scale, 1.0)


def check(root, run):
    cap = loader.Capture(root, run)
    man = cap.manifest
    rp, rp_path = import_replay()
    out = dict(run=run, replay_module=rp_path)
    log = cap.log
    r = rp.replay(log)
    out['replay'] = {k: v for k, v in r.items() if k not in ('closing_cash', 'cohorts')}
    out['replay_equal_in_capture_process'] = all(
        (r[k] == man['replay'][k]) or (isinstance(r[k], float) and math.isnan(r[k]))
        for k in man['replay'] if k in r and k != 'cohorts')

    C, REP, NS = log['C'], log['REP'], log['NS']
    mk = None
    monthly, values, rows = cap.monthly, cap.values, cap.month_rows
    fxv = {int(t): np.asarray(m['fxv']) for t, m in log['months'].items()}
    p = dict(cap.run_spec['strategy_params'])
    defaults = cap.universe['strategy_defaults']
    par = lambda k: p.get(k, defaults.get(k))                        # noqa: E731
    fx_cost, min_cash, op_cash = par('fx_cost'), par('min_cash'), par('operating_cash')
    books = log['books']
    worst = dict(value=0.0, mtm=0.0, floor=0.0, liquidity=0.0, need=0.0, base=0.0,
                 rows_cash=0.0, rows_coll=0.0, rows_receipts=0.0, rows_liab=0.0)
    where = {}

    def upd(k, x, t):
        if x > worst[k] or x != x:
            worst[k] = x
            where[k] = t

    prev_q = cap.opening['q']
    for i, t in enumerate(cap.months):
        mo = monthly[t]
        f = fxv[t]
        vals = values[t]
        q = mo['q']
        # value after the month
        pos = sum(float(q[d] @ vals[d]['pv']) for d in q)
        v = float(mo['cash'] @ f) + pos - float((mo['coll'] @ f).sum())
        row = rows[i]
        assert row['t'] == t
        upd('value', rel(v, row['value'], abs(row['value'])), t)
        # derivative MTM after the trades (replay's formula, captured leg values)
        mt = [0.0] * NS
        for d, u in q.items():
            b = books[d]
            if b['kind'] == 'flows':
                continue
            lv = vals[d]['lv']
            for pk in np.nonzero(u)[0]:
                for e in range(b['pk_lo'][pk], b['pk_lo'][pk + 1]):
                    l_ = b['pk_leg'][e]
                    if b['lg_deriv'][l_]:
                        mt[b['netting'][pk]] += u[pk] * b['pk_ratio'][e] * lv[l_] * f[b['lg_ccy'][l_]]
        scale = max(1.0, float(np.abs(mo['mtm_post']).sum()), abs(row['value']))
        upd('mtm', float(np.max(np.abs(np.asarray(mt) - mo['mtm_post']))) / scale, t)
        # operating base, floor, liquidity, funding need
        base = (float(mo['cash_pre'] @ f) - float((mo['coll_pre'] @ f).sum())
                + sum(float(prev_q[d] @ vals[d]['pv']) for d in prev_q))
        upd('base', rel(base, mo['operating_base'], abs(mo['operating_base'])), t)
        fl = max(min_cash, op_cash * base)
        upd('floor', rel(fl, mo['cash_floor'], abs(mo['cash_floor'])), t)
        lq = liquidity(mo['cash_call'], f, REP, fx_cost)
        upd('liquidity', rel(lq, mo['liquidity_pre'], abs(mo['liquidity_pre'])), t)
        upd('need', rel(fl - lq, mo['funding_need'], abs(mo['cash_floor'])), t)
        # month_row against the monthly record
        upd('rows_cash', float(np.max(np.abs(np.asarray(row['cash']) - mo['cash']))), t)
        upd('rows_coll', float(np.max(np.abs(np.asarray(row['coll']) - mo['coll'].sum(axis=1)))), t)
        upd('rows_receipts', float(np.max(np.abs(np.asarray(row['receipts']) - mo['receipts']))), t)
        upd('rows_liab', abs(row['liab_payment'] - cap.liabilities['payment'][t]), t)
        prev_q = q
    out['extra'] = worst
    out['extra_where'] = where
    out['months'] = len(cap.months)
    out['decisions'] = len(man['decisions'])
    out['cohorts_seen'] = len(man['cohorts'])
    return out


if __name__ == '__main__':
    loader.use_core()            # run_spec.pkl and universe.pkl hold almcore objects
    a = sys.argv[1:]
    root = a[0] if a and not a[0].isdigit() else loader.DEFAULT_ROOT
    runs = [int(x) for x in a if x.isdigit()] or [0, 2]
    for run in runs:
        print(json.dumps(check(root, run), default=float))
