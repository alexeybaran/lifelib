"""B: derivative bid-offer accounting checked from the legs and the curves (own leg pricer on
ctx.df / ctx.fixing_at, own par / strike algebra), not from struck_pool / deriv_cost.

Cases (path 0):
  1 swap bought   run 1  t=11  cohort 12 row 25 (USD receiver 2y) -- 12 months followed
  2 swap unwound  run 1  t=23  cohort 12 row 25 sold (230,996 of 320,414 units)
  3 FX fwd bought run 1  t=23  cohort 24 row 15 (FX fwd buy EUR)
  4 hedged pkg    run 37 t=11  cohort 12 row 24 (EUR bond 5y + XCCY), sold at 23
  5 asset swap    run 1  t=11  cohort 0 row 12 sold (USD bond 8y + payer IRS)
"""
import json
from common import *
from almcore.portfoliolib import decision as dec
import almcore.portfoliolib as pf

FIXED = 0
OUT = {}


def leg_pv(att, ctx, l, rate_override=None):
    """Own pricer: value per unit of leg l in its currency at ctx (flows after ctx.date)."""
    a = att.book.a
    c = int(att.sa['lg_disc'][l]); p = int(att.sa['lg_proj'][l]); ix = int(att.sa['lg_index'][l])
    zs = float(a['lg_zs'][l])
    v = 0.0; ann = 0.0
    for q in range(a['cf_lo'][l], a['cf_lo'][l + 1]):
        day = int(a['cf_date'][q]) - int(ctx.date)
        if day <= 0:
            continue
        P_ = ctx.df(c, day / 365.0) * np.exp(-zs * day / 365.0)
        if a['cf_kind'][q] == FIXED:
            amt = float(a['cf_amount'][q])
            if a['cf_accrual_period'][q] != 0.0:
                ann += float(a['cf_accrual_period'][q] * a['cf_nominal'][q]) * P_
                if rate_override is not None:
                    amt = rate_override * float(a['cf_accrual_period'][q] * a['cf_nominal'][q])
            v += amt * P_
            continue
        if a['cf_fixing_date'][q] <= ctx.date:
            F = ctx.fixing_at(ix, int(a['cf_fixing_date'][q]))
        else:
            s = ctx.df(p, (int(a['cf_index_start'][q]) - ctx.date) / 365.0)
            e = ctx.df(p, (int(a['cf_index_end'][q]) - ctx.date) / 365.0)
            F = (s / e - 1.0) / float(a['cf_index_tau'][q])
        v += (a['cf_gearing'][q] * F + a['cf_spread'][q]) * a['cf_accrual_period'][q] * a['cf_nominal'][q] * P_
    return v, ann


def pkg(att, ctx, k, deriv_only_legs=False, rate=None):
    """(value, fixed annuity, derivative value) of package k in reporting currency."""
    b = att.book
    fx = [ctx.fx_today(i) for i in range(2)]
    V = A = Vd = 0.0
    for e in range(b.pk_lo[k], b.pk_lo[k + 1]):
        l = b.pk_leg[e]; r_ = b.pk_ratio[e]
        v, an = leg_pv(att, ctx, l, rate)
        f = fx[int(att.lg_ccy[l])]
        V += r_ * v * f; A += r_ * an * f
        if b.lg_deriv[l]:
            Vd += r_ * v * f
    return V, A, Vd


def pkg_receipts(R, d, k, t):
    """The model's own receipts of one unit of package k of cohort d in month t (by ccy)."""
    q = np.zeros(R.cohort(d).book.npkg); q[k] = 1.0
    return pf.receipts_ccy(R.cohort(d), R.cohort_R(d), q, t, 2)[0]


def swap_entry(s, r, t, k, follow=12):
    P = m.Path[s]; R = P.Run[r]; d = t + 1
    att = R.cohort(d); ctx = P.ctx(t)
    con = att.book.contracts[k]
    u = float(R.new_cohorts(t)[d][k])
    rp = con['fixed_rate']
    V, A, _ = pkg(att, ctx, k)
    rstar = rp - V / A                       # par: V(r*) = 0, V affine with slope A
    h = R.param('swap_cost_bp_yr') * 1e-4
    cost_owner = h * abs(A)                  # 0.2bp of rate x fixed-leg annuity = 0.2 x DV01
    model_pv = float(R.val(d, t).pv[k])
    # trade cash for this package (entry): pf.trade_cash with entry flag, as the model calls it
    dq = np.zeros(att.book.npkg); dq[k] = u
    tc_entry = pf.trade_cash(att, dq, R.val(d, t), 2, None, fx=P.fxv(t), deriv_ccy=None, entry=True)[0]
    tc_mid = pf.trade_cash(att, dq, R.val(d, t), 2, None)[0]
    # VM: the netting set's collateral after month t vs before, and the new swaps' MTM in it
    ns = int(att.pk_netting[k])
    tr = R.trades(t)
    plcost = np.asarray(tr['plan'].cost, float)
    rec = dict(case=f'swap bought s={s} r={r} t={t} {con["label"]}', units=u, struck_rate=rp,
               mid_par_rate_own=rstar, strike_minus_mid_bp=(rp - rstar) * 1e4,
               annuity_per_unit=A, own_value_at_mid_per_unit=V, model_value_per_unit=model_pv,
               owner_cost_per_unit=cost_owner, day_one_value=u * model_pv, owner_cost=u * cost_owner,
               cash_at_trade_this_pkg=tc_entry.tolist(), cash_if_paid_at_mid=tc_mid.tolist(),
               entry_cost_all_new=tr['entry_cost'], plan_fee_by_ccy=plcost.tolist(),
               netting_set=ns, csa_ccy=int(R.csa_ccy()[ns]),
               coll_pre=float(R.coll_pre(t)[ns] @ P.fxv(t)), coll_after=float(R.coll(t)[ns] @ P.fxv(t)),
               mtm_before=float(R.mtm(t, False)[ns]), mtm_after=float(R.mtm(t, True)[ns]))
    # following months: coupon difference paid (model receipts of the struck swap vs the same
    # flows at the mid rate) and the MTM difference carried
    paid_diff = 0.0; paid_diff_pv = 0.0; rows = []
    a = att.book.a
    c_usd = None
    for t2 in range(t + 1, min(t + follow, R.last()) + 1):
        ctx2 = P.ctx(t2)
        Vs, A2, _ = pkg(att, ctx2, k)
        Vm, _, _ = pkg(att, ctx2, k, rate=rstar)
        recv = pkg_receipts(R, d, k, t2) @ np.asarray(P.fxv(t2))
        # mid-rate receipts in the same month: replace the fixed amounts paid in month t2
        diff = 0.0
        for e in range(att.book.pk_lo[k], att.book.pk_lo[k + 1]):
            l = att.book.pk_leg[e]
            for q in range(a['cf_lo'][l], a['cf_lo'][l + 1]):
                if a['cf_kind'][q] == FIXED and a['cf_accrual_period'][q] != 0 and a['cf_month'][q] == t2:
                    diff += (rp - rstar) * a['cf_accrual_period'][q] * a['cf_nominal'][q] * att.book.pk_ratio[e]
                    tau = (int(a['cf_date'][q]) - ctx.date) / 365.0
                    paid_diff_pv += (rp - rstar) * a['cf_accrual_period'][q] * a['cf_nominal'][q] * ctx.df(int(att.sa['lg_disc'][l]), tau)
        paid_diff += diff
        rows.append(dict(t=t2, model_pv=float(R.val(d, t2).pv[k]), own_pv_struck=Vs, own_pv_mid=Vm,
                         mtm_diff=Vs - Vm, coupon_diff_paid=diff, model_receipts=float(recv)))
    rec['follow'] = rows
    rec['coupon_diff_paid_total_per_unit'] = paid_diff
    rec['coupon_diff_paid_pv_at_trade_per_unit'] = paid_diff_pv
    last = rows[-1]
    rec['remaining_mtm_diff_per_unit_at_end'] = last['mtm_diff']
    rec['check_paid_plus_remaining_vs_cost'] = (paid_diff + last['mtm_diff'], -cost_owner)
    return rec


def swap_unwind(s, r, t, d, k):
    P = m.Path[s]; R = P.Run[r]
    att = R.cohort(d); ctx = P.ctx(t)
    pl = R.plan(t)
    sel = [(i, float(dq)) for i, (c, rr, dq) in enumerate(zip(pl.sell_cohort, pl.sell_row, pl.sell_dq))
           if int(c) == d and int(rr) == k]
    i, dq = sel[0]
    V, A, Vd = pkg(att, ctx, k)
    h = R.param('swap_cost_bp_yr') * 1e-4
    D = R.Decision[t]
    inp = D.inputs()
    hh = inp.held
    j = [x for x in range(hh.n) if int(hh.cohort[x]) == d and int(hh.row[x]) == k][0]
    dvec = np.zeros(att.book.npkg); dvec[k] = dq
    tc = pf.trade_cash(att, dvec, R.val(d, t), 2, None, fx=P.fxv(t),
                       deriv_ccy=np.where(att.pk_netting >= 0, R.csa_ccy()[np.maximum(att.pk_netting, 0)], -1))[0]
    # the plan's fee for this sale: units x held cost (to_tradeplan)
    fee = -dq * float(hh.cost[j])
    return dict(case=f'swap unwound s={s} r={r} t={t} cohort {d} row {k} {att.book.contracts[k]["label"]}',
                units_sold=-dq, mtm_per_unit_model=float(R.val(d, t).pv[k]), mtm_per_unit_own=V,
                annuity_per_unit=A, owner_cost_per_unit_annuity=h * abs(A),
                lp_cost_per_unit_krd=float(hh.cost_deriv[j]), lp_cost_cash_part=float(hh.cost_cash[j]),
                termination_cash=tc.tolist(), expected_termination=-dq * V,
                fee=fee, net_cash_after_collateral_release=float(tc @ P.fxv(t)) - fee + dq * V,
                plan_cost_total=float(np.asarray(pl.cost) @ P.fxv(t)))


def fx_entry(s, r, t, k):
    P = m.Path[s]; R = P.Run[r]; d = t + 1
    att = R.cohort(d); ctx = P.ctx(t)
    con = att.book.contracts[k]
    V, A, _ = pkg(att, ctx, k)
    # the struck USD amount r' (FIXED flows with accrual != 0 are the par leg)
    a = att.book.a
    legs = [att.book.pk_leg[e] for e in range(att.book.pk_lo[k], att.book.pk_lo[k + 1])]
    flows = [(int(l), q, a['cf_kind'][q], a['cf_amount'][q], a['cf_accrual_period'][q], a['cf_nominal'][q], int(att.lg_ccy[l]))
             for l in legs for q in range(a['cf_lo'][l], a['cf_lo'][l + 1])]
    par_q = [f for f in flows if f[4] != 0.0][0]
    rp = par_q[3] / (par_q[4] * par_q[5])
    rstar = rp - V / A
    u = float(R.new_cohorts(t)[d][k])
    eur_notional = [abs(f[3]) for f in flows if f[6] == 1][0]
    return dict(case=f'FX forward bought s={s} r={r} t={t} {con["label"]}', units=u, flows=[tuple(map(float, f[2:])) for f in flows],
                struck_fwd=rp, mid_fwd_own=rstar, fwd_spot=ctx.fx_spot(1, 0),
                own_value_at_mid_per_unit=V, model_value_per_unit=float(R.val(d, t).pv[k]),
                cost_discounted_3bp=R.param('fx_cost') * abs(rstar * A),
                cost_owner_3bp_x_notional_usd=R.param('fx_cost') * abs(rstar) * eur_notional,
                deriv_cost_formula_held=R.param('fx_cost') * float(dec.deriv_notional(att, np.asarray(P.fxv(t)))[k]),
                day_one_value=u * float(R.val(d, t).pv[k]))


def pkg_entry(s, r, t, k):
    P = m.Path[s]; R = P.Run[r]; d = t + 1
    att = R.cohort(d); ctx = P.ctx(t)
    V, A, Vd = pkg(att, ctx, k)
    v = R.val(d, t)
    u = float(R.new_cohorts(t)[d][k])
    D = R.Decision[t]; inp = D.inputs(); c = inp.cand
    i = int(np.searchsorted(c.row, k))
    pl = R.plan(t)
    dq = np.zeros(att.book.npkg); dq[k] = u
    dc = np.where(att.pk_netting >= 0, R.csa_ccy()[np.maximum(att.pk_netting, 0)], -1)
    tc = pf.trade_cash(att, dq, v, 2, None, fx=P.fxv(t), deriv_ccy=dc, entry=True)[0]
    yrs = (int(att.book.pk_last_month[k]) - t + 1) / 12
    nt = float(dec.deriv_notional(att, np.asarray(P.fxv(t)))[k])
    return dict(case=f'hedged package bought s={s} r={r} t={t} {att.book.contracts[k]["label"]}', units=u,
                own_value=V, model_pv=float(v.pv[k]), model_pvc=float(v.pvc[k]), model_pvd=float(v.pvd[k]), own_deriv_value=Vd,
                cand_cost_cash=float(c.cost_cash[i]), cand_cost_deriv=float(c.cost_deriv[i]),
                cand_vcash=float(c.vcash[i]), cand_ccy=int(c.ccy[i]), deriv_only=bool(c.deriv_only[i]),
                deriv_notional=nt, years=yrs, xccy_cost_formula=0.5e-4 * nt * yrs,
                fee_paid_cash=u * (float(c.cost_cash[i]) + float(c.cost_deriv[i])),
                fee_ccy=int(c.ccy[i]), trade_cash_pkg=tc.tolist(),
                deriv_value_booked=u * float(v.pvd[k]),
                csa_ccy=int(dc[k]))


def pkg_sale(s, r, t, d, k):
    P = m.Path[s]; R = P.Run[r]
    att = R.cohort(d); v = R.val(d, t)
    pl = R.plan(t)
    sel = [float(dq) for c, rr, dq in zip(pl.sell_cohort, pl.sell_row, pl.sell_dq) if int(c) == d and int(rr) == k]
    dq = sel[0]
    D = R.Decision[t]; hh = D.inputs().held
    j = [x for x in range(hh.n) if int(hh.cohort[x]) == d and int(hh.row[x]) == k][0]
    V, A, Vd = pkg(att, P.ctx(t), k)
    yrs = (int(att.book.pk_last_month[k]) - t + 1) / 12
    return dict(case=f'package sold s={s} r={r} t={t} cohort {d} row {k} {att.book.contracts[k]["label"]}', units_sold=-dq,
                model_pvc=float(v.pvc[k]), model_pvd=float(v.pvd[k]), own_pv=V, own_deriv=Vd,
                held_cost_cash=float(hh.cost_cash[j]), held_cost_deriv=float(hh.cost_deriv[j]),
                cost_deriv_if_notional_x_years=R.param('swap_cost_bp_yr') * 1e-4 * float(dec.deriv_notional(att, np.asarray(P.fxv(t)))[k]) * yrs,
                cost_deriv_owner_annuity=R.param('swap_cost_bp_yr') * 1e-4 * abs(A - (pkg(att, P.ctx(t), k)[1] if False else 0)),
                fee_cash=-dq * float(hh.cost[j]))


res = []
res.append(swap_entry(0, 1, 11, 25))
res.append(swap_entry(0, 1, 11, 26))
res.append(swap_unwind(0, 1, 23, 12, 25))
res.append(fx_entry(0, 1, 23, 15))
res.append(pkg_entry(0, 37, 11, 24))
res.append(pkg_sale(0, 37, 23, 12, 24))
res.append(pkg_sale(0, 1, 11, 0, 12))
for x in res:
    print(json.dumps(x, indent=1, default=float))
json.dump(res, open('bo_check.json', 'w'), indent=1, default=float)
