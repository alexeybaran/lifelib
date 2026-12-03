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

usage: python bench/fixture_review5.py [reinvest] [rule] [swaps]   (default: all)"""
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


def _swap_notional(R, t):
    """(gross, net) notional of the interest-rate swaps held after the decision at t: the
    decision's held units less its sales plus its purchases; net signed by the key-rate
    sensitivity, + where a swap's runs as a bond's (a receiver), - otherwise (a payer)."""
    inp = R.Decision[t].inputs()
    pl = R.decision(t)['plan']
    h, c = inp.held, inp.cand
    g = n = 0.0
    if h is not None and h.n:
        q = np.asarray(h.q, float).copy()
        key = {(int(a), int(b)): i for i, (a, b) in enumerate(zip(h.cohort, h.row))}
        for a, b, x in zip(pl.sell_cohort, pl.sell_row, pl.sell_units):
            i = key[(int(a), int(b))]
            q[i] -= np.sign(q[i]) * abs(x)
        bond = (~h.deriv) & (np.abs(h.kr).sum(1) > 0)
        sb = np.sign(h.kr[bond].sum()) if bond.any() else 1.0
        for i in np.nonzero(h.deriv & (h.kind == 1))[0]:
            g += abs(q[i]) * h.notional[i]
            n += abs(q[i]) * h.notional[i] * np.sign(q[i] * h.kr[i].sum()) * sb
    else:
        sb = 1.0
    for r_, x in zip(pl.buy_rows, pl.buy_units):
        ci = int(np.searchsorted(c.row, r_))
        if c.deriv[ci] and c.kind[ci] == 1:
            g += abs(x) * c.notional[ci]
            n += abs(x) * c.notional[ci] * np.sign(x * c.kr[ci].sum()) * sb
    return float(g), float(n)


def swaps(m):
    out = []
    for s in PATHS:
        for r in (0, 13):
            R = m.Path[s].Run[r]
            for t in range(R.v0(), R.last() + 1):
                if R.is_decision(t):
                    g, n = _swap_notional(R, t)
                    out.append(dict(s=s, run=r, t=t, gross=g, net=n))
    return out


def main():
    want = [a for a in sys.argv[1:] if a in ('reinvest', 'rule', 'swaps')] or \
        ['reinvest', 'rule', 'swaps']
    m = F.get()
    OUT.mkdir(parents=True, exist_ok=True)
    for w in want:
        res = globals()[w](m)
        (OUT / f'fixture_{w}.json').write_text(json.dumps(res, indent=1, default=float))
        print(w, len(res), 'rows ->', OUT / f'fixture_{w}.json')


if __name__ == '__main__':
    main()
