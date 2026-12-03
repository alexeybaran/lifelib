"""Tenth check (review of 721f2d7): the model's plan checks under attack, on the T=36 test
fixture (exported, pure Python, no compile).  Each case patches the strategy object of one
(path, run) and evaluates the run; records PlanError / other error / accepted + effects.
usage: python attacks.py [case ...]   -> JSON lines"""
import sys, json, math, traceback
from dataclasses import replace
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
import almcore_path; almcore_path.setup()
import numpy as np
import model_fixture as F
from almcore import portfoliolib as pf
from almcore.portfoliolib import plan_from_units, liquidity
from model import replay

m = F.get()
USED = set()


def summarise(R, s, r):
    out = {}
    rs = [R.month_row(t) for t in range(R.v0(), R.last() + 1)]
    vals = [x['value'] for x in rs]
    out['value_end'] = vals[-1]
    out['cash_min_rep'] = min(float(np.asarray(R.cash(t)) @ m.Path[s].fxv(t)) for t in range(R.v0(), R.last() + 1))
    out['shortfall_max'] = max(x['shortfall'] for x in rs)
    bal = max(abs(v) for v in vals if v == v) if any(v == v for v in vals) else float('nan')
    out['id_cash_rel'] = max(max(abs(v) for v in x['id_cash']) for x in rs) / bal
    out['id_value_rel'] = max(abs(x['id_value']) for x in rs if not math.isnan(x['id_value'])) / bal
    out['id_units'] = max(x['id_units'] for x in rs)
    out['nonfinite_cash_months'] = sum(not np.all(np.isfinite(x['cash'])) for x in rs)
    out['floor_gap'] = {t: R.floor_gap(t) for t in range(R.v0(), R.last() + 1) if R.is_decision(t)}
    try:
        rp = replay.replay(replay.trade_log(R))
        out['replay'] = {k: rp[k] for k in ('monthly_cash_rel', 'monthly_units_abs', 'short_min',
                                             'oversold_max', 'cash_rel') if k in rp}
    except Exception as e:
        out['replay_error'] = f'{type(e).__name__}: {e}'[:300]
    return out


def run_case(name, s, r, patch, months=None, summary=True, baseline=False):
    assert (s, r) not in USED, (s, r)
    USED.add((s, r))
    R = m.Path[s].Run[r]
    st = R.strategy()
    if not baseline:
        patch(st)
    rec = dict(case=name, s=s, r=r, kind=st.kind)
    try:
        for t in range(R.v0(), (R.last() if months is None else months) + 1):
            R.cash(t)
        rec['result'] = 'accepted'
        if summary:
            rec.update(summarise(R, s, r))
    except pf.PlanError as e:
        rec['result'] = 'PlanError'
        rec['msg'] = str(e)[:400]
    except Exception as e:
        rec['result'] = type(e).__name__
        rec['msg'] = str(e)[:300]
        rec['tb'] = traceback.format_exc()[-700:]
    print(json.dumps(rec, default=float), flush=True)
    return rec


def on_decide(fn):
    """patch: st.decide replaced by fn(orig, inp, trial, k)."""
    def p(st):
        orig = st.decide
        st.decide = lambda inp, trial=0, k=0: fn(orig, inp, trial, k)
    return p


def bond(inp, which='first'):
    c = inp.cand
    ok = np.nonzero(c.eligible & c.live & ~c.deriv & (c.ccy == inp.reporting) & (c.vcash > 0))[0]
    return int(ok[0])


def held_bond(inp):
    h = inp.held
    return int(np.nonzero(~h.deriv & (h.q > 0) & (h.free > 1.0))[0][0])


def sale(pl, h, i, u, dq=None):
    return replace(pl, sell_cohort=h.cohort[[i]], sell_row=h.row[[i]], sell_units=np.array([u]),
                   sell_dq=np.array([-np.sign(h.q[i]) * u if dq is None else dq]),
                   sell_price=h.v[[i]], sell_cash=h.vcash[[i]], sell_ccy=h.ccy[[i]])


CASES = {}


def case(f):
    CASES[f.__name__] = f
    return f


# ------------------------------------------------- the ninth check's misbehaviours
@case
def oversell_1p5(s=0, r=68):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k); h = inp.held
        if h is None: return pl
        i = held_bond(inp)
        return sale(pl, h, i, 1.5 * h.q[i])
    return run_case('oversell 1.5x held', s, r, on_decide(f))


@case
def sell_encumbered(s=0, r=15):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k); h = inp.held
        enc = np.nonzero(~h.deriv & (h.q > 0) & (h.free < h.q - 1e-6))[0]
        if not len(enc):
            return pl
        i = int(enc[0])
        return sale(replace(pl, sell_cohort=pl.sell_cohort[:0], sell_row=pl.sell_row[:0],
                            sell_units=pl.sell_units[:0], sell_dq=pl.sell_dq[:0]), h, i, float(h.q[i]))
    return run_case('sell encumbered units (all held of an encumbered bond)', s, r, on_decide(f))


@case
def overbuy_3x(s=0, r=69):
    def f(orig, inp, trial, k):
        c = inp.cand; buy = np.zeros(c.n); i = bond(inp)
        buy[i] = 3.0 * liquidity(inp, inp.cash) / (c.vcash[i] * inp.fx[c.ccy[i]] + c.cost[i])
        return plan_from_units(inp, buy, None, status='rule', method='overbuy')
    return run_case('buy 3x liquidity', s, r, on_decide(f))


@case
def nan_raw(s=1, r=68):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        u = np.array(pl.buy_units, float); u[0] = np.nan
        return replace(pl, buy_units=u)
    return run_case('NaN in raw buy_units', s, r, on_decide(f), summary=False)


@case
def inf_raw(s=1, r=69):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        u = np.array(pl.buy_units, float); u[0] = np.inf
        return replace(pl, buy_units=u)
    return run_case('inf in raw buy_units', s, r, on_decide(f), summary=False)


@case
def nan_helper(s=1, r=70):
    """NaN through plan_from_units (the documented helper)."""
    def f(orig, inp, trial, k):
        c = inp.cand; buy = np.zeros(c.n); i = bond(inp)
        buy[i] = 100.0; buy[i + 1] = np.nan
        return plan_from_units(inp, buy, None, status='rule', method='nan_helper')
    return run_case('NaN via plan_from_units', s, r, on_decide(f), months=12, summary=False)


@case
def nan_sell_helper(s=9001, r=68):
    def f(orig, inp, trial, k):
        h = inp.held; sell = np.zeros(h.n); sell[held_bond(inp)] = np.nan
        return plan_from_units(inp, None, sell, status='rule', method='nan_sell_helper')
    return run_case('NaN sale via plan_from_units', s, r, on_decide(f), months=12, summary=False)


@case
def short_vector_helper(s=9001, r=69):
    """buy vector one shorter than the pool through plan_from_units."""
    def f(orig, inp, trial, k):
        c = inp.cand; buy = np.zeros(c.n - 1); buy[-1] = 100.0
        return plan_from_units(inp, buy, None, status='rule', method='short_vec')
    return run_case('buy vector n-1 via plan_from_units', s, r, on_decide(f), months=12, summary=False)


@case
def long_vector_helper(s=9001, r=70):
    def f(orig, inp, trial, k):
        c = inp.cand; buy = np.zeros(c.n + 1); buy[-1] = 100.0
        return plan_from_units(inp, buy, None, status='rule', method='long_vec')
    return run_case('buy vector n+1 via plan_from_units', s, r, on_decide(f), months=12, summary=False)


@case
def short_sell_vector_helper(s=9003, r=68):
    def f(orig, inp, trial, k):
        h = inp.held; sell = np.zeros(h.n - 1); sell[0] = 0.5
        return plan_from_units(inp, None, sell, status='rule', method='short_sell_vec')
    return run_case('sell vector n-1 via plan_from_units', s, r, on_decide(f), months=12, summary=False)


@case
def misaligned_raw(s=9003, r=69):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        return replace(pl, buy_units=np.asarray(pl.buy_units)[:-1])
    return run_case('raw buy_units one short', s, r, on_decide(f), months=12, summary=False)


@case
def row_not_in_pool(s=9003, r=70):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        return replace(pl, buy_rows=np.asarray(pl.buy_rows) + 10_000_000)
    return run_case('row not in pool', s, r, on_decide(f), months=12, summary=False)


@case
def bought_twice(s=9004, r=68):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        rows = np.asarray(pl.buy_rows).copy(); rows[1] = rows[0]
        return replace(pl, buy_rows=rows)
    return run_case('row bought twice', s, r, on_decide(f), months=12, summary=False)


@case
def negative_buy(s=9004, r=69):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        u = np.array(pl.buy_units, float); u[0] = -u[0]
        return replace(pl, buy_units=u)
    return run_case('negative purchase', s, r, on_decide(f), months=12, summary=False)


@case
def flip(s=9004, r=70):
    """sell_dq with the wrong sign (would increase the holding)."""
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k); h = inp.held
        i = held_bond(inp)
        return sale(pl, h, i, 1.0, dq=+1.0)
    return run_case('sell_dq increases the holding', s, r, on_decide(f), months=12, summary=False)


@case
def fx_unknown(s=F.FWD, r=68):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        return replace(pl, fx_from=np.array([0]), fx_to=np.array([5]), fx_amount=np.array([1.0]),
                       fx_rate=np.array([1.0]))
    return run_case('FX to an unknown currency', s, r, on_decide(f), months=13, summary=False)


@case
def fx_negative_amount(s=F.FWD, r=69):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        return replace(pl, fx_from=np.array([0]), fx_to=np.array([1]), fx_amount=np.array([-1.0e4]),
                       fx_rate=np.array([inp.fx[0] / inp.fx[1]]))
    return run_case('FX negative amount', s, r, on_decide(f), months=13, summary=False)


@case
def fx_cost_rate_bad(s=F.FWD, r=70):
    def f(orig, inp, trial, k):
        return replace(orig(inp, trial, k), fx_cost_rate=-0.5)
    return run_case('fx_cost_rate -0.5', s, r, on_decide(f), months=13, summary=False)


# ------------------------------------------------- new attacks
def fx_attack(mult, cost_rate):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        rep = int(inp.reporting); o = 1 - rep
        # convert 10,000 of the reporting currency into the other at mult x the market rate
        return replace(pl, fx_from=np.array([rep]), fx_to=np.array([o]), fx_amount=np.array([1.0e4]),
                       fx_rate=np.array([mult * inp.fx[rep] / inp.fx[o]]), fx_cost_rate=cost_rate)
    return f


@case
def fx_fake_rate(s=1, r=0):
    """an FX conversion at 10x the market rate, no FX cost (the rule's plan + this)."""
    return run_case('FX at 10x market rate, cost 0 (rule run 0)', s, r, on_decide(fx_attack(10.0, 0.0)))


@case
def fx_fake_rate_base(s=1, r=0):
    return run_case('baseline of fx_fake_rate (rule run 0, path 1)', s, r, None, baseline=True)


@case
def fx_market_rate(s=9001, r=0):
    return run_case('FX at market rate, cost 0 (rule run 0, path 9001)', s, r, on_decide(fx_attack(1.0, 0.0)))


@case
def buffer_after_neg(s=0, r=70):
    """overbuy 3x liquidity and claim a post-plan buffer of -1e12: the funding top-up is skipped?"""
    def f(orig, inp, trial, k):
        c = inp.cand; buy = np.zeros(c.n); i = bond(inp)
        buy[i] = 3.0 * liquidity(inp, inp.cash) / (c.vcash[i] * inp.fx[c.ccy[i]] + c.cost[i])
        pl = plan_from_units(inp, buy, None, status='rule', method='overbuy_buf')
        return replace(pl, diagnostics=dict(pl.diagnostics, buffer_after=-1e12))
    return run_case('buy 3x liquidity + diagnostics buffer_after=-1e12', s, r, on_decide(f))


@case
def buffer_after_nan(s=1, r=15):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        return replace(pl, diagnostics=dict(pl.diagnostics, buffer_after=float('nan')))
    return run_case('diagnostics buffer_after=NaN (rule run 15)', s, r, on_decide(f))


@case
def fund_negative_cost(s=9001, r=15):
    """override fund(): the core's funding plan with its cost made negative (x -100)."""
    def p(st):
        orig = st.fund
        def fund(*a, **kw):
            pl = orig(*a, **kw)
            return replace(pl, cost=-100.0 * np.abs(np.asarray(pl.cost, float)) - 1.0e4 * (np.arange(len(pl.cost)) == 0))
        st.fund = fund
    return run_case('fund() override with cost -100x - 1e4', s, r, p)


@case
def fund_negative_cost_base(s=9003, r=15):
    return run_case('baseline run 15 path 9003', s, r, None, baseline=True)


@case
def reinvest_bad(s=9001, r=31):
    """override reinvest(): cost made -1e4 and buy row -1 (wraps to the pool's last row)."""
    def p(st):
        orig = st.reinvest
        def reinvest(*a, **kw):
            pl = orig(*a, **kw)
            if not len(pl.buy_rows):
                return pl
            return replace(pl, cost=np.asarray(pl.cost, float) - 1.0e4)
        st.reinvest = reinvest
    return run_case('reinvest() override with cost - 1e4', s, r, p)


@case
def reinvest_row_neg(s=9003, r=31):
    def p(st):
        orig = st.reinvest
        def reinvest(*a, **kw):
            pl = orig(*a, **kw)
            if not len(pl.buy_rows):
                return pl
            rows = np.asarray(pl.buy_rows).copy(); rows[0] = -1
            return replace(pl, buy_rows=rows)
        st.reinvest = reinvest
    return run_case('reinvest() override with buy row -1', s, r, p)


@case
def not_live(s=0, r=0):
    """buy a candidate with live=False."""
    def f(orig, inp, trial, k):
        c = inp.cand
        nl = np.nonzero(~c.live)[0]
        print(json.dumps(dict(note='not-live candidates', t=int(inp.as_of), n=int(len(nl)),
                              n_cand=int(c.n), vcash=[float(x) for x in c.vcash[nl][:5]],
                              tenor=[float(x) for x in c.tenor[nl][:5]])), flush=True)
        if not len(nl):
            return orig(inp, trial, k)
        buy = np.zeros(c.n); buy[nl[0]] = 1000.0
        return plan_from_units(inp, buy, None, status='rule', method='notlive')
    return run_case('buy a not-live candidate', s, r, on_decide(f))


@case
def oversell_within_tol(s=9001, r=69):
    """sell a whole holding x (1 + 0.9e-9): passes, leaves a short?"""
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k); h = inp.held
        if h is None: return pl
        ok = np.nonzero(~h.deriv & (h.q > 0) & (h.free == h.q) & (h.q > 10))[0]
        i = int(ok[np.argmax(h.q[ok])])
        u = float(h.q[i]) * (1 + 0.9e-9)
        print(json.dumps(dict(note='oversell_within_tol', t=int(inp.as_of), held=float(h.q[i]), sold=u,
                              excess=u - float(h.q[i]))), flush=True)
        return sale(pl, h, i, u)
    return run_case('whole holding sold x (1 + 0.9e-9)', s, r, on_decide(f))


@case
def oversell_small_abs(s=9003, r=69):
    """a holding below 1 unit: sold + 0.9e-9 units absolute (relative ~1e-9/q)."""
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k); h = inp.held
        if h is None: return pl
        ok = np.nonzero(~h.deriv & (h.q > 0) & (h.free == h.q))[0]
        i = int(ok[np.argmin(h.q[ok])])
        u = float(h.q[i]) + 0.9e-9
        print(json.dumps(dict(note='oversell_small_abs', t=int(inp.as_of), held=float(h.q[i]), sold=u)), flush=True)
        return sale(pl, h, i, u)
    return run_case('smallest holding sold + 0.9e-9 units', s, r, on_decide(f))


@case
def split_sale(s=9004, r=0):
    """the same unit sold in two lines, each within free, together 1.6x free."""
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k); h = inp.held
        i = held_bond(inp); u = 0.8 * float(h.free[i]); sg = -np.sign(h.q[i])
        return replace(pl, sell_cohort=np.r_[pl.sell_cohort, h.cohort[[i, i]]],
                       sell_row=np.r_[pl.sell_row, h.row[[i, i]]],
                       sell_units=np.r_[pl.sell_units, [u, u]], sell_dq=np.r_[pl.sell_dq, [sg * u, sg * u]],
                       sell_price=np.r_[pl.sell_price, h.v[[i, i]]], sell_cash=np.r_[pl.sell_cash, h.vcash[[i, i]]],
                       sell_ccy=np.r_[pl.sell_ccy, h.ccy[[i, i]]])
    return run_case('one unit sold in two lines (1.6x free)', s, r, on_decide(f), months=12, summary=False)


@case
def float_rows(s=9004, r=1):
    def f(orig, inp, trial, k):
        pl = orig(inp, trial, k)
        return replace(pl, buy_rows=np.asarray(pl.buy_rows, float))
    return run_case('buy_rows as floats', s, r, on_decide(f), months=12, summary=False)


@case
def not_a_tradeplan(s=9004, r=3):
    def f(orig, inp, trial, k):
        return {'buy': []}
    return run_case('decide returns a dict', s, r, on_decide(f), months=12, summary=False)


# ------------------------------------------------- second process: baselines on the same (path, run)
@case
def base_1_0(): return run_case('baseline rule run 0 path 1', 1, 0, None, baseline=True)
@case
def base_9001_15(): return run_case('baseline run 15 path 9001', 9001, 15, None, baseline=True)
@case
def base_9001_31(): return run_case('baseline run 31 path 9001', 9001, 31, None, baseline=True)
@case
def overbuy_0_70(): return overbuy_3x(0, 70)
@case
def fx_market_cost_base_9001_0(): return run_case('baseline rule run 0 path 9001', 9001, 0, None, baseline=True)


if __name__ == '__main__':
    names = sys.argv[1:] or list(CASES)
    for n in names:
        try:
            CASES[n]()
        except Exception as e:
            print(json.dumps(dict(case=n, harness_error=f'{type(e).__name__}: {e}'[:300],
                                  tb=traceback.format_exc()[-600:])), flush=True)


