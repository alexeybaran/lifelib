"""Strategic asset allocation (SAA) and monthly reinvestment (owner, 2026-12-02).

* **Buckets** are a declared grouping of package attributes (framework-neutral): by default
  currency x asset class (the package family) x tenor bucket (remaining months, ``edges``).
  Cash is not a bucket; a derivative-only package has no cash-instrument value and so no
  weight (hedges are rebalanced at decisions only).
* **SAA** at a decision: the post-trade allocation of the cash-instrument value by bucket
  (weights summing to 1), stored with the decision (small) and read by later months.
* **Reinvestment** in a month without a decision: liquidity above the cash target (beyond a
  tolerance) is invested in the SAA proportions in that month's candidates, one bucket at a
  time: the bucket's representative candidate (``mode='representative'``: the eligible row of
  the median remaining term) or pro rata over the bucket's eligible rows
  (``mode='pro_rata'``).  Buckets without an eligible candidate are skipped and the others
  renormalised.  Proportional transaction cost on the amount bought.  A ``TradePlan`` with
  ``method='reinvest'``.
"""
from __future__ import annotations

import numpy as np

from .tradeplan import TradePlan

DAYS_PER_MONTH = 30.4375


def _ccy_name(book, p):
    if getattr(book, 'kind', 'legs') == 'flows':
        return book.ccy_names[p]
    return book.names['ccy'][int(book.pk_ccy[p])]


def bucket_keys(book, date, edges=(36, 120), attrs=('ccy', 'family', 'tenor')):
    """Bucket key per package of a (prepared or attached) book at ``date``: a tuple of the
    declared attributes -- 'ccy' (currency name), 'family', 'tenor' (bucket of the remaining
    months over ``edges``), or any contract attribute by name."""
    b = getattr(book, 'book', book)
    months = (np.asarray(b.pk_last_pay, dtype=float) - float(date)) / DAYS_PER_MONTH
    tb = np.searchsorted(np.asarray(edges, float), months, side='left')
    out = []
    for p in range(b.npkg):
        k = []
        for a in attrs:
            if a == 'ccy':
                k.append(_ccy_name(b, p))
            elif a == 'family':
                k.append(b.pk_family[p])
            elif a == 'tenor':
                k.append(int(tb[p]))
            else:
                k.append(b.contracts[p].get(a))
        out.append(tuple(k))
    return out


def weights(parts):
    """SAA weights from ``parts`` = [(keys, value per package (cash-instrument part,
    reporting), units)]: {bucket: share of the total value}; derivative-only packages (value 0)
    carry no weight."""
    tot = {}
    for keys, pvc, q in parts:
        v = np.maximum(np.asarray(q, float), 0.0) * np.maximum(np.asarray(pvc, float), 0.0)
        for k, x in zip(keys, v):
            if x > 0:
                tot[k] = tot.get(k, 0.0) + float(x)
    s = sum(tot.values())
    return {k: x / s for k, x in sorted(tot.items())} if s > 0 else {}


def drift(saa, current):
    """Half the L1 distance between two allocations (0: equal, 1: disjoint)."""
    ks = set(saa) | set(current)
    return 0.5 * sum(abs(saa.get(k, 0.0) - current.get(k, 0.0)) for k in ks)


def representatives(keys, last_pay, eligible, per_bucket=1):
    """Rows of a template to price for reinvestment: per bucket the eligible rows of the
    median remaining term (``per_bucket`` of them, around the median), in row order."""
    by = {}
    for p, (k, ok) in enumerate(zip(keys, eligible)):
        if ok:
            by.setdefault(k, []).append(p)
    rows = []
    for k, ps in by.items():
        ps = sorted(ps, key=lambda p: (last_pay[p], p))
        mid = len(ps) // 2
        lo = max(0, mid - per_bucket // 2)
        rows += ps[lo:lo + per_bucket]
    return np.array(sorted(rows), dtype=np.int64)


def reinvest_plan(as_of, amount, saa, keys, price, cash_price, ccy, eligible, cost, C, rep,
                  mode='representative', last_pay=None):
    """Invest ``amount`` (reporting, gross of the cost) in the SAA proportions over the pool
    rows (``keys`` per row, ``price`` reporting value per unit, ``cash_price`` per unit in the
    row's currency ``ccy``).  A TradePlan (method 'reinvest') buying pool rows."""
    z = np.zeros(0)
    zi = np.zeros(0, np.int64)
    rows_by = {}
    for p, (k, ok) in enumerate(zip(keys, eligible)):
        if ok and price[p] > 0 and k in saa and saa[k] > 0:
            rows_by.setdefault(k, []).append(p)
    w = {k: saa[k] for k in rows_by}
    s = sum(w.values())
    buy = {}
    by_bucket = {}
    if amount > 0 and s > 0:
        net = amount / (1.0 + cost)
        for k, ps in sorted(rows_by.items()):
            a = net * w[k] / s
            by_bucket[k] = a
            if mode == 'representative':
                ps = sorted(ps, key=lambda p: ((last_pay[p] if last_pay is not None else 0), p))
                ps = [ps[len(ps) // 2]]
            elif mode != 'pro_rata':
                raise ValueError(f'unknown reinvestment mode {mode!r}')
            for p in ps:
                buy[p] = buy.get(p, 0.0) + (a / len(ps)) / price[p]
    rows = np.array(sorted(buy), dtype=np.int64)
    units = np.array([buy[p] for p in rows])
    pr = np.asarray(price, float)[rows] if len(rows) else z
    cp = np.asarray(cash_price, float)[rows] if len(rows) else z
    cc = np.asarray(ccy, np.int64)[rows] if len(rows) else zi
    c = np.zeros(C)
    c[rep] = float(units @ pr) * cost if len(rows) else 0.0
    delta = np.zeros(C)
    for u, x, k in zip(units, cp, cc):
        delta[int(k)] -= u * x
    delta[rep] -= c[rep]
    return TradePlan(as_of=int(as_of), status='reinvest', method='reinvest', ncur=C,
                     buy_rows=rows, buy_units=units, buy_price=pr, buy_cash=cp, buy_ccy=cc,
                     sell_cohort=zi, sell_row=zi, sell_units=z, sell_dq=z, sell_price=z,
                     sell_cash=z, sell_ccy=zi, fx_from=zi, fx_to=zi, fx_amount=z, fx_rate=z,
                     fx_cost_rate=0.0, cost=c, cash_delta=delta,
                     diagnostics=dict(amount=float(amount), bought=float(units @ pr) if len(rows) else 0.0,
                                      by_bucket={'|'.join(map(str, k)): float(v) for k, v in by_bucket.items()},
                                      buckets_skipped=sorted('|'.join(map(str, k)) for k in saa
                                                             if k not in rows_by)))
