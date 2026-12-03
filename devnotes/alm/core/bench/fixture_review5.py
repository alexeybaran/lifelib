"""Fifth-review measurements on the T = 36 fixture (the exported test model; no compile): one
JSON object per section, written to results/fifth_review/fixture_<section>.json and echoed.

  reinvest  F2 / F5: per run and path, the amount reinvested between decisions and the
            receipts of those months, the mean cash share, and at each decision after the
            first: the forced need, the forced sales, all sales, and the value sold of the
            units the reinvestment bought since the previous decision (cohorts born in a
            reinvestment month).  Runs: 29 / 46 / 47 (rule annually: 'next_decision' /
            'current' / 'at_next_decision'), 30 / 48 / 49 (LP annually), 62 / 63 / 64 (LP every
            6 months: the three targets), 62 / 65 / 66 (LP every 6 months: source 'saa' /
            'decision' / 'hybrid'), 41-44 (annual sources).
  rule      F1: every rule run's decisions: turnover, sales, purchases, forced need, the
            key-rate overlay (bond sales, margin sales, swap notional struck and unwound),
            bid-offer, the key-rate gap left beyond the band.
  swaps     F1b: gross and net (signed: receiver +, payer -) swap notional held after each
            decision of the rule runs 0 and 13 (kr_rebalance 'swaps' / 'bonds').

  relaxed   F3: run 25 at month 23, as it is and at a 90% floor, 'count' / 'clip', multipliers
            1 / 5; the bid-offer's range over the minimisers of the relaxation.

usage: python bench/fixture_review5.py [reinvest] [rule] [swaps] [relaxed]   (default: all)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'tests')]
import almcore_path  # noqa: E402
almcore_path.setup()

import numpy as np  # noqa: E402
import model_fixture as F  # noqa: E402

OUT = HERE.parent / 'results' / 'fifth_review'
PATHS = (0, 1, F.STRESS_DEC_ID)


def _reinvest_run(m, s, r):
    R = m.Path[s].Run[r]
    f = m.Path[s].fxv
    dec = [t for t in range(R.v0(), R.last() + 1) if R.is_decision(t)]
    reinv_month, receipts, cash_share = {}, 0.0, []
    for t in range(R.v0(), R.last() + 1):
        row = R.month_row(t)
        cash_share.append(float(R.cash(t) @ f(t)) / max(abs(R.value(t)), 1e-9))
        if R.is_decision(t) or not dec or t < dec[0]:
            continue
        receipts += float(np.asarray(row['receipts'], float) @ f(t)) \
            if np.ndim(row['receipts']) else float(row['receipts'])
        pl = R.plan(t)
        if pl.method == 'reinvest' and len(pl.buy_units):
            reinv_month[t] = float(np.asarray(pl.buy_units, float) @ np.asarray(pl.buy_price, float))
    rows = []
    for k, t in enumerate(dec[1:], 1):
        prev = dec[k - 1]
        pl = R.decision(t)['plan']
        tv = pl.diagnostics['turnover']
        h = R.Decision[t].inputs().held
        born = {u + 1 for u in reinv_month if prev < u < t}
        sold_reinv = 0.0
        if h is not None and h.n:
            key = {(int(c), int(w)): i for i, (c, w) in enumerate(zip(h.cohort, h.row))}
            oc = getattr(h, 'origin_cohort', h.cohort)
            for c_, w_, u_ in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
                i = key[(int(c_), int(w_))]
                if int(oc[i]) in born and not h.deriv[i]:
                    sold_reinv += abs(u_ * h.vcash[i])
        rows.append(dict(t=t, reinvested_since=sum(v for u, v in reinv_month.items() if prev < u < t),
                         forced_need=tv['forced_need'], forced_sales=tv['forced_sales'],
                         sales=tv['sales'], purchases=tv['purchases'],
                         sold_of_reinvested=sold_reinv))
    reinv = float(sum(reinv_month.values()))
    return dict(s=s, run=r, label=str(R.run_spec().label), target=str(R.param('reinvest_target')),
                source=str(R.param('reinvest_source')), decision_every=R.run_spec().decision_every,
                reinvested=reinv, receipts=receipts,
                reinvested_share_of_receipts=reinv / receipts if receipts > 0 else None,
                months_reinvesting=len(reinv_month), cash_share_mean=float(np.mean(cash_share)),
                forced_need_at_decisions=float(sum(x['forced_need'] for x in rows)),
                forced_sales_at_decisions=float(sum(x['forced_sales'] for x in rows)),
                sold_of_reinvested=float(sum(x['sold_of_reinvested'] for x in rows)),
                per_decision=rows)


def reinvest(m):
    runs = (29, 46, 47, 30, 48, 49, 62, 63, 64, 65, 66, 41, 42, 43, 44)
    return [_reinvest_run(m, s, r) for s in PATHS for r in runs]


def rule(m):
    specs = F.specs()
    runs = [r for r, sp in sorted(specs.items()) if sp.strategy.kind == 'rule']
    out = []
    for s in (0, F.STRESS_DEC_ID):
        for r in runs:
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if not R.is_decision(t):
                    continue
                d = R.decision(t)['plan'].diagnostics
                tv, k = d['turnover'], d.get('kr_rebalance', {})
                out.append(dict(s=s, run=r, t=t, turnover_share=tv['turnover_share'],
                                sales=tv['sales'], purchases=tv['purchases'],
                                forced_need=tv['forced_need'], base=tv['base'],
                                bidoffer=tv['bidoffer_bonds'] + tv['bidoffer_derivs'],
                                kr={a: (b if isinstance(b, (str, dict)) else float(b))
                                    for a, b in k.items()}))
    return out


def _key_of(months):
    keys = np.array([24, 60, 120, 240, 360])
    return int(np.argmin(np.abs(keys - max(float(months), 0.0))))


def _swap_notional(R, t):
    """(gross, net) notional of the interest-rate swaps held after the decision at t: the
    decision's held units less its sales plus its purchases; net signed by the key-rate
    sensitivity, + where a swap's runs as a bond's (a receiver), - otherwise (a payer)."""
    inp = R.Decision[t].inputs()
    pl = R.decision(t)['plan']
    h, c = inp.held, inp.cand
    g = n = 0.0
    byk = {}
    as_of = int(inp.as_of)
    if h is not None and h.n:
        q = np.asarray(h.q, float).copy()
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, x in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
            i = key[(int(a), int(b))]
            q[i] -= np.sign(q[i]) * abs(x)
        bond = (~h.deriv) & (np.abs(h.kr).sum(1) > 0)
        sb = np.sign(h.kr[bond].sum()) if bond.any() else 1.0
        for i in np.nonzero(h.deriv & (h.kind == 1))[0]:
            x_ = abs(q[i]) * h.notional[i] * np.sign(q[i] * h.kr[i].sum()) * sb
            g += abs(q[i]) * h.notional[i]
            n += x_
            k_ = (int(h.ccy[i]), _key_of(h.last[i] - as_of))
            byk[k_] = byk.get(k_, 0.0) + x_
    else:
        sb = 1.0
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


def swaps(m):
    out = []
    for s in PATHS:
        for r in (0, 13):
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if R.is_decision(t):
                    g, n, k = _swap_notional(R, t)
                    out.append(dict(s=s, run=r, t=t, gross=g, net=n, net_by_key=k))
    return out


def relaxed(m):
    """F3: run 25 at month 23 (paths 0, 9003) as it is and at the reviewer's 90% floor, under
    'count' / 'clip' and bid-offer multipliers 1 / 5: the rows relaxed, the cash shortfall,
    the key-rate breach, the purchases' stressed change, the bid-offer; and the range of the
    bid-offer over the minimisers of the weighted relaxation (``solve.relaxed_range``)."""
    from dataclasses import replace
    from almcore.portfoliolib import StrategySpec, strategy as pfs, decision as dec
    from almcore.mandate import xmandate, solve
    out = []
    for s in (0, F.STRESS_DEC_ID):
        R = m.Path[s].Run[25]
        inp = R.Decision[23].inputs()
        for case, x in (('as is', inp), ('floor 90%', replace(inp, floor=0.9 * R.value_pre(23)))):
            for how in ('count', 'clip'):
                for mult in (1.0, 5.0):
                    sp = pfs.make(StrategySpec('mandate', (('operating_cash', 0.70),
                                                           ('relaxed_purchase_gains', how),
                                                           ('bidoffer_mult', mult))),
                                  m.Strategy.defaults)
                    pl = sp.decide(x)
                    rel = pl.diagnostics.get('relaxation', [])
                    tv = pl.diagnostics['turnover']
                    hq, cq = dec.post_units(x, pl)
                    rows = {}
                    for n, _, v in rel:
                        k = n.split('[')[0]
                        rows[k] = rows.get(k, 0.0) + v
                    out.append(dict(s=s, case=case, setting=how, mult=mult, status=pl.status,
                                    cash_relaxed=pfs.cash_relaxed(pl), relaxed_rows=rows,
                                    gains=[float(cq @ x.cand.dvd[:, k])
                                           for k in range(x.cand.dvd.shape[1])],
                                    bidoffer=tv['bidoffer_bonds'] + tv['bidoffer_derivs'],
                                    deriv_notional_traded=tv['deriv_notional_traded'],
                                    plan_digest=str(hash((tuple(pl.buy_rows),
                                                          tuple(np.asarray(pl.buy_units).round(9)),
                                                          tuple(np.asarray(pl.sell_units).round(9)))))))
            for cap in (False, True):
                y = replace(x, cap_gains=True) if cap else x
                sp = pfs.make(StrategySpec('mandate', (('operating_cash', 0.70),)),
                              m.Strategy.defaults)
                pl = xmandate.decide(sp.mandate(y.settings.codes), *dec.to_mandate_objects(y),
                                     pricing=0, keep=True)
                mm, _, _, sol = pl.diagnostics['_model']
                bo = sum(sol.lp.obj_vec[t] for t in ('bidoffer_bonds', 'bidoffer_derivs', 'fx_cost'))
                lo, hi = solve.relaxed_range(mm, sol.lp, bo)
                out.append(dict(s=s, case=case, setting='range', cap_gains=cap,
                                bidoffer_term_min=lo, bidoffer_term_max=hi))
    return out


def main():
    want = [a for a in sys.argv[1:] if a in ('reinvest', 'rule', 'swaps', 'relaxed')] or \
        ['reinvest', 'rule', 'swaps', 'relaxed']
    m = F.get()
    OUT.mkdir(parents=True, exist_ok=True)
    for w in want:
        res = globals()[w](m)
        (OUT / f'fixture_{w}.json').write_text(json.dumps(res, indent=1, default=float))
        print(w, len(res), 'rows ->', OUT / f'fixture_{w}.json')


if __name__ == '__main__':
    main()
