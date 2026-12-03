"""B (cont.): hedged package entry with the right candidate row; key-rate DV01 vs annuity
for held swaps (the unwind cost); rule-3 alternative for a package's derivative part."""
import json
from bo_check_lib import *
P = m.Path[0]
# --- hedged package bought, run 37 t=11
R = P.Run[37]; t = 11; d = 12
D = R.Decision[t]; inp = D.inputs(); c = inp.cand; pool = D.pool()
pl = R.decision(t)['plan']
rows = pl.buy_rows[pl.buy_rows < pool.npkg]
att = R.cohort(d)
for k in range(att.book.npkg):
    if att.book.pk_family[k] != 'HEDGED_FX_BOND':
        continue
    prow = int(rows[k]); i = int(np.nonzero(c.row == prow)[0][0])
    u = float(R.new_cohorts(t)[d][k]); v = R.val(d, t)
    V, A, Vd = pkg(att, P.ctx(t), k)
    yrs = (int(att.book.pk_last_month[k]) - t + 1) / 12
    nt = float(dec.deriv_notional(att, np.asarray(P.fxv(t)))[k])
    tr = R.trades(t)
    dc = np.where(att.pk_netting >= 0, R.csa_ccy()[np.maximum(att.pk_netting, 0)], -1)
    dq = np.zeros(att.book.npkg); dq[k] = u
    tc = pf.trade_cash(att, dq, v, 2, None, fx=P.fxv(t), deriv_ccy=dc, entry=True)[0]
    # EUR float leg annuity of the XCCY (where an off-mid spread would go): spread slope
    b = att.book; a = b.a
    f = [P.ctx(t).fx_today(j) for j in range(2)]
    ann_eur = 0.0
    for e in range(b.pk_lo[k], b.pk_lo[k + 1]):
        l = b.pk_leg[e]
        if b.lg_deriv[l] and int(att.lg_ccy[l]) == 1:
            for q in range(a['cf_lo'][l], a['cf_lo'][l + 1]):
                day = int(a['cf_date'][q]) - P.ctx(t).date
                if day > 0 and a['cf_kind'][q] == 1:
                    ann_eur += a['cf_accrual_period'][q] * a['cf_nominal'][q] * P.ctx(t).df(int(att.sa['lg_disc'][l]), day / 365) * b.pk_ratio[e] * f[1]
    cost_d = float(c.cost_deriv[i]); cost_c = float(c.cost_cash[i])
    out = dict(case='hedged package bought s=0 r=37 t=11 ' + b.contracts[k]['label'], pool_row=prow, units=u,
               own_value=V, model_pv=float(v.pv[k]), model_pvc=float(v.pvc[k]), model_pvd=float(v.pvd[k]),
               own_deriv_value=Vd, cand_vcash=float(c.vcash[i]), cand_ccy=int(c.ccy[i]),
               cand_cost_cash=cost_c, cand_cost_cash_bp_of_usd_value=cost_c / float(v.pvc[k]) * 1e4,
               cand_cost_deriv=cost_d, xccy_formula=0.5e-4 * nt * yrs, deriv_notional=nt, years=yrs,
               fee_total=u * (cost_c + cost_d), fee_deriv_part=u * cost_d,
               trade_cash_pkg=tc.tolist(), deriv_value_booked_usd=u * float(v.pvd[k]), csa_ccy=int(dc[k]),
               plan_fee_by_ccy=np.asarray(tr['plan'].cost, float).tolist(),
               eur_float_annuity_usd=ann_eur,
               offmid_spread_shift_bp=cost_d / abs(ann_eur) * 1e4 if ann_eur else None)
    print(json.dumps(out, indent=1, default=float))
# --- held derivative-only units: LP cost (key-rate DV01) vs annuity
for (r, t) in ((1, 23), (37, 23), (40, 23)):
    R = P.Run[r]; D = R.Decision[t]; hh = D.inputs().held
    print(f'--- run {r} t={t}: held derivative-only units, LP cost_deriv vs 0.2bp x fixed annuity')
    for j in range(hh.n):
        dd, k = int(hh.cohort[j]), int(hh.row[j])
        att = R.cohort(dd)
        if not dec.deriv_only(att)[k] or dec.deriv_type(att)[k] != dec.DERIV_IRS:
            continue
        V, A, _ = pkg(att, P.ctx(t), k)
        rem = (int(att.book.pk_last_month[k]) - t + 1) / 12
        print(f'  c{dd} r{k} {att.book.contracts[k]["label"]:24s} remaining {rem:5.2f}y  LP cost {hh.cost_deriv[j]:.4e}  '
              f'0.2bp x annuity {0.2e-4 * abs(A):.4e}  ratio {hh.cost_deriv[j] / (0.2e-4 * abs(A)):.3f}  '
              f'notional x years (funding) {0.2e-4 * rem:.4e}')
