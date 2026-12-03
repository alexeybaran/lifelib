"""m2: one bid-offer measure per derivative, recomputed from the flows with an own leg pricer
(bo_check_lib.leg_pv): IRS 0.2bp x fixed-leg annuity, XCCY 0.5bp x the paid floating leg's
annuity, FX forward 3bp x delivered reporting amount x DF.  Compared with: the unit table
(held / candidate cost_deriv: unwind and the objective's penalty), deriv_annuity_cost at the
month's ctx (funding), the struck pool's day-one value at mid (entry), the month's entry_cost
in the accounts and the replay's cash."""
from bo_check_lib import *
from almcore.portfoliolib import decision as dec
from almcore.assetlib.books import FIXED as FX_, FLOAT as FL_
from types import SimpleNamespace


def own_cost(att, ctx, k, R):
    b = att.book; a = b.a
    con = b.contracts[k] if k < len(b.contracts) else {}
    fx = [ctx.fx_today(i) for i in range(2)]
    irs = 0.0; xp = 0.0; xr = 0.0; fxd = 0.0; fxd_rep = 0.0
    types = set()
    for e in range(b.pk_lo[k], b.pk_lo[k + 1]):
        l = b.pk_leg[e]
        if not b.lg_deriv[l]:
            continue
        r_ = abs(float(b.pk_ratio[e])); f = fx[int(att.lg_ccy[l])]
        c = int(att.sa['lg_disc'][l])
        ann_fixed = ann_float = deliver = 0.0; paid = False; hasfix = hasfl = False
        for q in range(a['cf_lo'][l], a['cf_lo'][l + 1]):
            day = int(a['cf_date'][q]) - int(ctx.date)
            if day <= 0:
                continue
            P_ = ctx.df(c, day / 365.0)
            if a['cf_nominal'][q] < 0: paid = True
            if a['cf_kind'][q] == FX_:
                hasfix = True
                if a['cf_accrual_period'][q] != 0:
                    ann_fixed += abs(a['cf_accrual_period'][q] * a['cf_nominal'][q]) * P_ * f * r_
                deliver += abs(a['cf_amount'][q]) * P_ * f * r_
            elif a['cf_kind'][q] == FL_:
                hasfl = True
                ann_float += abs(a['cf_accrual_period'][q] * a['cf_nominal'][q]) * P_ * f * r_
        irs = max(irs, ann_fixed)
        if hasfl:
            if paid: xp = max(xp, ann_float)
            else: xr = max(xr, ann_float)
        if int(att.lg_ccy[l]) == 0: fxd_rep = max(fxd_rep, deliver)
        fxd = max(fxd, deliver)
    ty = int(dec.deriv_type(b)[k])
    if ty == dec.DERIV_IRS:
        return 'IRS', R.param('swap_cost_bp_yr') * 1e-4 * irs
    if ty == dec.DERIV_XCCY:
        return 'XCCY', R.param('xccy_cost_bp_yr') * 1e-4 * (xp if xp > 0 else xr)
    if ty == dec.DERIV_FXFWD:
        return 'FXFWD', R.param('fx_cost') * (fxd_rep if fxd_rep > 0 else fxd)
    return 'none', 0.0


def st_of(R):
    return SimpleNamespace(bond_cost=R.param('bond_cost'), swap_cost_bp_yr=R.param('swap_cost_bp_yr'),
                           fx_cost=R.param('fx_cost'), xccy_cost_bp_yr=R.param('xccy_cost_bp_yr'),
                           bond_half_spread=tuple(R.param('bond_half_spread')))


worst = {}
for s, r, t in ((0, 1, 23), (0, 37, 11), (0, 37, 23), (0, 0, 23), (9003, 1, 23), (0, 1, 11)):
    P = m.Path[s]; R = P.Run[r]; ctx = P.ctx(t)
    inp = R.Decision[t].inputs()
    h, c = inp.held, inp.cand
    st = st_of(R)
    print(f'=== s={s} r={r} t={t}')
    # held (seasoned): unit-table cost (unwind) vs own vs funding measure
    for j in range(h.n):
        d, k = int(h.cohort[j]), int(h.row[j])
        att = R.cohort(d)
        if getattr(att, 'kind', 'legs') != 'legs' or not att.book.pk_has_deriv[k]:
            continue
        ty, oc = own_cost(att, ctx, k, R)
        fund = float(dec.deriv_annuity_cost(att, ctx, st)[k])
        tab = float(h.cost_deriv[j])
        rel = max(abs(tab - oc), abs(fund - oc)) / max(abs(oc), 1e-300)
        worst[('held', ty)] = max(worst.get(('held', ty), 0.0), rel)
        if j % 7 == 0 or ty in ('XCCY', 'FXFWD'):
            print(f'  held cohort {d:3d} row {k:3d} {ty:5s} {att.book.contracts[k].get("label", "")[:30]:30s} own {oc:.6e} unit-table {tab:.6e} funding {fund:.6e} rel {rel:.1e} units {float(h.q[j]) if hasattr(h, "q") else float("nan"):,.0f}')
    # candidates (entry): unit-table cost (objective) vs own vs struck day-one value at mid
    pool = R.Decision[t].pool()
    pv = R.Decision[t].pool_values().pv
    for i in range(c.n):
        k = int(c.row[i])
        if k >= pool.book.npkg or not pool.book.pk_has_deriv[k]:
            continue
        ty, oc = own_cost(pool, ctx, k, R)
        tab = float(c.cost_deriv[i])
        dov = float(pv[k] if pv is not None else np.nan)
        # the struck derivative part's value at mid (own pricer)
        V, A, Vd = pkg(pool, ctx, k)
        rel = max(abs(tab - oc), abs(-Vd - oc)) / max(abs(oc), 1e-300)
        worst[('cand', ty)] = max(worst.get(('cand', ty), 0.0), rel)
        if i % 5 == 0 or ty != 'IRS':
            print(f'  cand row {k:3d} {ty:5s} {pool.book.contracts[k].get("label", "")[:30]:30s} own {oc:.6e} unit-table {tab:.6e} own day-one deriv value {Vd:.6e} rel {rel:.1e}')
    # accounts: entry_cost of the month = - sum u x pvd of new packages with derivatives, and = sum u x own cost
    tr = R.trades(t)
    own_entry = 0.0
    for d, u in R.new_cohorts(t).items():
        att = R.cohort(d)
        if getattr(att, 'kind', 'legs') != 'legs':
            continue
        for k in np.nonzero(np.asarray(u))[0]:
            if att.book.pk_has_deriv[k]:
                own_entry += float(u[k]) * own_cost(att, ctx, k, R)[1]
    pl = R.decision(t)['plan']
    tv = pl.diagnostics['turnover']
    print(f'  accounts entry_cost {tr["entry_cost"]:.6f}  own sum u x cost (bought) {own_entry:.6f}  plan bidoffer_derivs (bought+sold) {tv["bidoffer_derivs"]:.6f}')
print('worst relative difference by kind:', {k: f'{v:.1e}' for k, v in worst.items()})
