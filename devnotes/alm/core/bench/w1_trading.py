"""Trading at W1 decisions (owner, 2026-12-03): per run, the turnover (min of sales and
purchases), sales, purchases and bid-offer paid at each decision as shares of the decision's
base; derivative notional traded and held; round trips (value sold at a decision of units bought
at the decision before it, as a share of those purchases: churn); and every month's trading
cost (bond bid-offer in the price, derivatives' day-one value, FX conversion).  One JSON line per
run.  usage: python bench/w1_trading.py MODEL_DIR PACKAGE RUN [RUN ...] [--s S] [--T T]"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import almcore_path  # noqa: E402
almcore_path.setup()

from model import export  # noqa: E402


def _opt(name, default):
    return int(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def _key_of(months):
    keys = np.array([24, 60, 120, 240, 360])
    return int(np.argmin(np.abs(keys - max(float(months), 0.0))))


def swap_notional(D, pl):
    """(gross, net) notional of the interest-rate swaps held after a decision: its held units
    less its sales plus its purchases; net signed + where a swap's key-rate risk runs as a
    bond's (a receiver), - otherwise (a payer).  Fifth review F1b."""
    inp = D.inputs()
    h, c = inp.held, inp.cand
    g = n = 0.0
    byk = {}
    as_of = int(inp.as_of)
    sb = 1.0
    if h is not None and h.n:
        q = np.asarray(h.q, float).copy()
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, x in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
            i = key[(int(a), int(b))]
            q[i] -= np.sign(q[i]) * abs(x)
        bond = (~h.deriv) & (np.abs(h.kr).sum(1) > 0)
        sb = float(np.sign(h.kr[bond].sum())) if bond.any() else 1.0
        for i in np.nonzero(h.deriv & (h.kind == 1))[0]:
            x_ = abs(q[i]) * h.notional[i] * np.sign(q[i] * h.kr[i].sum()) * sb
            g += abs(q[i]) * h.notional[i]
            n += x_
            k_ = (int(h.ccy[i]), _key_of(h.last[i] - as_of))
            byk[k_] = byk.get(k_, 0.0) + x_
    for r_, x in zip(pl.buy_rows, pl.buy_units):
        ci = int(np.searchsorted(c.row, r_))
        if c.deriv[ci] and c.kind[ci] == 1:
            x_ = abs(x) * c.notional[ci] * np.sign(x * c.kr[ci].sum()) * sb
            g += abs(x) * c.notional[ci]
            n += x_
            k_ = (int(c.ccy[ci]), _key_of(c.tenor[ci]))
            byk[k_] = byk.get(k_, 0.0) + x_
    # net by key: the offsetting notional at one currency and key is what netting removes
    return float(g), float(n), float(sum(abs(v) for v in byk.values()))


def run_trading(m, s, r, T):
    P = m.Path[s]
    R = P.Run[r]
    last = min(R.last(), R.v0() + T)
    dec = [t for t in range(R.v0(), last + 1) if R.is_decision(t)]
    rows, bought_prev = [], {}
    cost_all = entry_all = 0.0
    drift = []
    reinv = 0.0
    unplaced = 0.0
    cash_share = []
    for t in range(R.v0() + 1, last + 1):
        tr = R.trades(t)
        cost_all += tr['cost_rep']
        entry_all += tr['entry_cost']
        if str(R.param('between')) == 'reinvest' and t >= (min([u for u in range(R.v0(), last + 1)
                                                                 if R.is_decision(u)] or [last]) + 1):
            drift.append(float(R.saa_drift(t)))
            pl_ = R.plan(t)
            if pl_.method == 'reinvest':
                reinv += float(np.asarray(pl_.buy_units, float) @ np.asarray(pl_.buy_price, float))
                unplaced += float(pl_.diagnostics.get('unplaced', 0.0))
        cash_share.append(float(R.cash(t) @ m.Path[s].fxv(t)) / max(abs(R.value(t)), 1e-9))
    krt = dict(bond_sales=0.0, margin_sales=0.0, swap_notional=0.0, bond_bidoffer=0.0,
               swap_bidoffer=0.0, swap_unwound=0.0, purchases_held_back=0.0, ladder_short=0.0,
               gap_left=0.0)
    gap_cause = {}                       # seventh check M1: the gap left by cause, all decisions
    for t in dec:
        D = R.Decision[t]
        pl = R.decision(t)['plan']
        tv = pl.diagnostics.get('turnover')
        if tv is None:
            continue
        kr_ = pl.diagnostics.get('kr_rebalance', {})
        for k_, v_ in kr_.items():
            if k_ in krt and k_ != 'gap_left':
                krt[k_] += float(v_)
        gl_ = kr_.get('gap_left', {})
        krt['gap_left'] += float(sum(gl_.values()))
        for key_, v_ in gl_.items():
            c_ = kr_.get('gap_cause', {}).get(key_, 'other')
            gap_cause[c_] = gap_cause.get(c_, 0.0) + float(v_)
        h = D.inputs().held
        dn_held = float(np.abs(h.q[h.deriv]) @ h.notional[h.deriv]) if h.n else 0.0
        key = {(int(c), int(w)): i for i, (c, w) in enumerate(zip(h.cohort, h.row))} if h.n else {}
        oc = getattr(h, 'origin_cohort', h.cohort)
        prev = dec[dec.index(t) - 1] if dec.index(t) > 0 else None
        # round trips: cash instruments sold now that were bought at the previous decision
        # (origin cohort prev + 1); derivative notional sold (unwound)
        rt = dn_sold = 0.0
        for c_, w_, u_ in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
            i = key[(int(c_), int(w_))]
            if h.deriv[i]:
                dn_sold += abs(u_) * h.notional[i]
            elif prev is not None and int(oc[i]) == prev + 1:
                rt += abs(u_ * h.vcash[i])
        # derivative notional bought (struck)
        c = D.inputs().cand
        k = np.searchsorted(c.row, pl.buy_rows)
        db = c.deriv[k] if len(k) else np.zeros(0, bool)
        dn_bought = float(np.abs(np.asarray(pl.buy_units, float)[db]) @ c.notional[k][db]) \
            if db.any() else 0.0
        disc = tv['sales'] - tv['forced_sales']
        sw_g, sw_n, sw_k = swap_notional(D, pl)
        rows.append(dict(t=t, base=tv['base'], dn_sold=dn_sold, dn_bought=dn_bought,
                         swap_gross=sw_g, swap_net=sw_n, swap_net_by_key=sw_k,
                         margin_sales=float(pl.diagnostics.get('kr_rebalance', {})
                                            .get('margin_sales', 0.0)),
                         discretionary_switch=min(disc, tv['purchases']),
                         sales=tv['sales'], purchases=tv['purchases'],
                         turnover=tv['turnover'], forced=tv['forced_sales'],
                         bo_bonds=tv['bidoffer_bonds'], bo_derivs=tv['bidoffer_derivs'],
                         dn_traded=tv['deriv_notional_traded'], dn_held=dn_held,
                         round_trip=rt, round_trip_share=rt / bought_prev[prev]
                         if prev is not None and bought_prev.get(prev, 0.0) > 0 else 0.0))
        bought_prev[t] = tv['purchases']

    def tot(k):
        return float(sum(x[k] for x in rows))
    base = tot('base')
    sh = [x['turnover'] / x['base'] for x in rows if x['base'] > 0]
    return dict(run=r, s=s, decisions=len(rows), label=str(R.run_spec().label),
                sales_share=tot('sales') / base, purchases_share=tot('purchases') / base,
                turnover_share=tot('turnover') / base,
                turnover_share_max=max(sh) if sh else 0.0,
                turnover_share_median=float(np.median(sh)) if sh else 0.0,
                forced_share=tot('forced') / base, forced_sales=tot('forced'),
                reinvest_target=str(R.param('reinvest_target')),
                reinvest_source=str(R.param('reinvest_source')),
                bidoffer_bonds=tot('bo_bonds'), bidoffer_derivs=tot('bo_derivs'),
                bidoffer_share=(tot('bo_bonds') + tot('bo_derivs')) / base,
                deriv_notional_traded=tot('dn_traded'),
                deriv_notional_held_mean=float(np.mean([x['dn_held'] for x in rows])) if rows else 0.0,
                deriv_notional_held_last=rows[-1]['dn_held'] if rows else 0.0,
                deriv_notional_sold=tot('dn_sold'), deriv_notional_bought=tot('dn_bought'),
                discretionary_switch_share=tot('discretionary_switch') / base,
                decisions_switch_over_5pct=int(sum(x['discretionary_switch'] > 0.05 * x['base']
                                                   for x in rows)),
                round_trip=tot('round_trip'),
                round_trip_share_max=max([x['round_trip_share'] for x in rows], default=0.0),
                trading_cost_all_months=cost_all, deriv_entry_cost_all_months=entry_all,
                kr_rebalance=krt, gap_cause=gap_cause, reinvested=reinv, unplaced=unplaced,
                cash_share_mean=float(np.mean(cash_share)) if cash_share else None,
                saa_drift_mean=float(np.mean(drift)) if drift else None,
                saa_drift_max=float(np.max(drift)) if drift else None,
                per_decision=rows)


def main():
    folder, pkg = sys.argv[1], sys.argv[2]
    runs = [int(a) for a in sys.argv[3:] if a.lstrip('-').isdigit()
            and sys.argv[sys.argv.index(a) - 1] not in ('--s', '--T')]
    s = _opt('--s', 0)
    m = export.load(folder, pkg)
    T = _opt('--T', int(m.Path.horizon))
    for r in runs:
        print(json.dumps(run_trading(m, s, r, T), default=float), flush=True)


if __name__ == '__main__':
    main()
