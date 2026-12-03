from common import *
from almcore.portfoliolib import decision as dec
import model.helpers as mh
for s, r, t in [(0, 25, 11), (0, 1, 23), (1, 37, 23), (9003, 1, 23)]:
    P = m.Path[s]; R = P.Run[r]
    D = R.Decision[t]
    inp = D.inputs()
    dp = R.decision(t)['plan']
    f = np.asarray(P.fxv(t))
    C = len(f)
    _, tc, hl = mh.plan_trades(dp, t, R.new_cohorts(t), R.cohort, lambda d: R.val(d, t),
                               lambda d: R.haircut_rates(d, t, 'sales'), R.qty(t - 1), C)
    conv, fxc = mh.plan_fx(dp, C, f)
    # strategy's view of trades: cash_delta (includes cost, fx)
    model_trade = tc - np.asarray(dp.cost, float) + conv
    d_trade = float((model_trade - np.asarray(dp.cash_delta, float)) @ f)
    liq_ad = R.liquidity_after_decision(t)
    strat = dec.liquidity_after(inp, dp)
    # margin: model vm after decision minus vm_pre
    q = R.held_after_decision(t)
    print(f"s={s} r={r} t={t} {dp.method}: strategy liq={strat['liquidity']:,.3f} model liq_after_decision={liq_ad:,.3f} diff={liq_ad-strat['liquidity']:,.3f}; "
          f"trade cash model-strategy={d_trade:,.4f}; haircut={float(hl@f):.3f}; buys={len(dp.buy_rows)} sells={len(dp.sell_units)} fx={len(dp.fx_from)} cost={float(np.asarray(dp.cost)@f):,.2f}")
    # per-buy: price used by strategy vs model value
    pool = D.pool()
    v = R.val(t + 1, t) if (t + 1) in R.new_cohorts(t) else None
    if v is not None:
        nb = R.new_cohorts(t)[t + 1]
        print('   new cohort: units', len(nb), ' strategy buy_cash*units', float(np.sum(dp.buy_units * dp.buy_cash * f[dp.buy_ccy])),
              ' model pv*units', float(nb @ v.pv), ' pvc', float(nb @ v.pvc), ' pvd', float(nb @ v.pvd))
