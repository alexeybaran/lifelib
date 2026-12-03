"""Strategic asset allocation (SAA) and monthly reinvestment (owner, 2026-12-02).

* **Buckets** are a declared grouping of package attributes (framework-neutral): by default
  currency x asset class (the package family) x tenor bucket (remaining months, ``edges``).
  Cash is not a bucket; a derivative-only package has no cash-instrument value and so no
  weight (hedges are rebalanced at decisions only).
* **SAA** at a decision: the post-trade allocation of the cash-instrument value by bucket
  (weights summing to 1), stored with the decision (small) and read by later months.
* **Reinvestment** in a month without a decision: liquidity above the cash target (beyond a
  tolerance) is invested in the SAA proportions in that month's candidates, one bucket at a
  time, spread equally over the bucket's rows in the month's pool (``representatives``: the
  median-term row of each of several issuers) and clipped by the mandate's limits.  Buckets
  without an eligible candidate: their weight spread over the others or kept in cash.
  Proportional transaction cost on the amount bought.  A ``TradePlan`` with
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
    last_pay = np.asarray(b.pk_last_pay, dtype=float)
    if getattr(b, 'kind', 'legs') == 'flows' and b.npkg:
        # a supplied row: its last expected receipt as of the node (core change 3, ABS-3)
        node = b.conv.month(int(date)) + 1
        from ..scenariolib.schema import node_date
        last_pay = np.array([node_date(b.conv.base_date, int(m) + 1)
                             for m in b.expected_last(node)], dtype=float)
    months = (last_pay - float(date)) / DAYS_PER_MONTH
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


def representatives(keys, last_pay, eligible, per_bucket=1, issuer=None, issuers=1, room=None):
    """Rows of a template to price for reinvestment, in row order.  Per bucket: with
    ``issuer`` names and ``issuers`` > 1 (second review N2), the median-term eligible row of
    each of up to ``issuers`` issuers of the bucket -- those with the most room under the
    issuer limit (``room`` {name: room}; exempt issuers: inf), ties by name; without ``room``
    evenly spaced over the bucket's issuers in name order; else the ``per_bucket`` rows around
    the bucket's median remaining term."""
    by = {}
    for p, (k, ok) in enumerate(zip(keys, eligible)):
        if ok:
            by.setdefault(k, []).append(p)
    rows = []
    for k, ps in by.items():
        ps = sorted(ps, key=lambda p: (last_pay[p], p))
        if issuer is not None and issuers > 1:
            names = sorted({str(issuer[p]) for p in ps})
            if room is not None:
                names = sorted(names, key=lambda n: (-room.get(n, np.inf), n))[:issuers]
            elif len(names) > issuers:
                names = [names[int(i * len(names) / issuers)] for i in range(issuers)]
            for nm in names:
                own = [p for p in ps if str(issuer[p]) == nm]
                rows.append(own[len(own) // 2])
            continue
        mid = len(ps) // 2
        lo = max(0, mid - per_bucket // 2)
        rows += ps[lo:lo + per_bucket]
    return np.array(sorted(rows), dtype=np.int64)


def limit_caps(limits, attr, name, base):
    """Maximum invested value of label ``name`` of attribute ``attr`` under the mandate's
    limits (``Limit`` objects keyed by names; exempt names and attributes without a maximum:
    no cap)."""
    cap = np.inf
    for lim in limits or ():
        if lim.attr != attr or name in tuple(lim.exempt):
            continue
        mx = lim.max_share
        for k, lo, hi in lim.per_key:
            if k == name:
                mx = hi
        cap = min(cap, mx * base)
    return cap


def reinvest_plan(as_of, amount, saa, keys, price, cash_price, ccy, eligible, cost, C, rep,
                  last_pay=None, *, labels=None, limits=None,
                  held_inv=None, base=None, turnover_cap=None, fx=None, fx_cost=0.0,
                  cash=None, skipped='renormalise', posting=None):
    """Invest ``amount`` (reporting, gross of costs) in the SAA proportions over the pool rows
    (``keys`` per row, ``price`` reporting value per unit, ``cash_price`` per unit in the row's
    currency ``ccy``).  A TradePlan (method 'reinvest') buying pool rows.

    * a bucket's amount is spread equally over the pool's rows in it (several issuers per
      bucket: ``representatives``; second review N2);
    * buckets the pool does not offer: their weight is spread over the offered ones
      (``skipped='renormalise'``, the SAA measured over the offered buckets) or kept in cash
      ('cash');
    * each purchase is clipped by the mandate's maximum shares (``limits``: issuer, rating,
      sector ... by name; ``labels`` {attr: name per row}) on the current holdings
      (``held_inv`` {attr: {name: value}}) and ``base`` (assets) -- a clip, not an
      optimisation: what a clip leaves is spread again over the bucket's rows with room, and
      what no row can take stays in cash and is reported (``unplaced``);
    * ``turnover_cap``: at most this much bought (None: investing cash is not turnover);
    * foreign rows are paid from foreign cash, the rest converted from the reporting currency
      in the plan at ``fx_cost`` (``fx`` by currency, ``cash`` the cash held) -- the cost is in
      the amount sized (N9);
    * ``posting`` [row] (reporting per unit): a derivative part struck off-mid posts its
      bid-offer as margin (fourth round) -- in the amount sized, not in the fee."""
    z = np.zeros(0)
    zi = np.zeros(0, np.int64)
    rows_by = {}
    for p, (k, ok) in enumerate(zip(keys, eligible)):
        if ok and price[p] > 0 and k in saa and saa[k] > 0:
            rows_by.setdefault(k, []).append(p)
    w = {k: saa[k] for k in rows_by}
    s = sum(w.values()) if skipped == 'renormalise' else sum(saa.values())
    if skipped not in ('renormalise', 'cash'):
        raise ValueError(f"skipped must be 'renormalise' or 'cash', not {skipped!r}")
    fx = np.ones(C) if fx is None else np.asarray(fx, float)
    ccy = np.asarray(ccy, np.int64)
    # reporting cash spent per unit of reporting value bought: cost, and the FX conversion
    conv_f = np.where(ccy != rep, 1.0 / (1.0 - fx_cost), 1.0) if len(ccy) else z
    budget = float(amount) if turnover_cap is None else min(float(amount), float(turnover_cap))
    cost_a = np.broadcast_to(np.asarray(cost, float), (len(keys),))   # per row (bid-offer)
    post_a = np.zeros(len(keys)) if posting is None else np.asarray(posting, float)
    inv = {a: dict(v) for a, v in (held_inv or {}).items()}
    buy = {}
    by_bucket = {}
    clipped = 0.0
    if budget > 0 and s > 0:
        for k, ps in sorted(rows_by.items()):
            a = budget * w[k] / s
            by_bucket[k] = a
            open_ = list(ps)
            left = a
            for _ in range(len(ps)):                 # clip; re-spread over rows with room
                if left <= 1e-9 * max(a, 1.0) or not open_:
                    break
                share, left, still = left / len(open_), 0.0, []
                for p in open_:
                    spend = price[p] * (conv_f[p] + cost_a[p]) + post_a[p]   # reporting per unit
                    want = share / spend                         # units
                    room = np.inf
                    if labels is not None and limits:
                        for attr, names in labels.items():
                            nm = names[p]
                            room = min(room, limit_caps(limits, attr, nm, base)
                                       - inv.get(attr, {}).get(nm, 0.0))
                    unit_val = cash_price[p] * fx[ccy[p]]
                    got = want if want * unit_val <= room else max(room, 0.0) / max(unit_val, 1e-300)
                    left += (want - got) * spend
                    if got < want:
                        pass                                     # at its limit: closed
                    else:
                        still.append(p)
                    if got <= 0:
                        continue
                    buy[p] = buy.get(p, 0.0) + got
                    if labels is not None:
                        for attr, names in labels.items():
                            d = inv.setdefault(attr, {})
                            d[names[p]] = d.get(names[p], 0.0) + got * unit_val
                open_ = still
            clipped += left
    rows = np.array(sorted(buy), dtype=np.int64)
    units = np.array([buy[p] for p in rows])
    pr = np.asarray(price, float)[rows] if len(rows) else z
    cp = np.asarray(cash_price, float)[rows] if len(rows) else z
    cc = ccy[rows] if len(rows) else zi
    c = np.zeros(C)
    c[rep] = float(units @ (pr * cost_a[rows])) if len(rows) else 0.0
    delta = np.zeros(C)
    for u, x, k in zip(units, cp, cc):
        delta[int(k)] -= u * x
    delta[rep] -= c[rep]
    if len(rows):
        delta[rep] -= float(units @ post_a[rows]) / fx[rep]     # the margin posted
    # FX: convert from the reporting currency what the foreign cash held does not cover
    held_cash = np.zeros(C) if cash is None else np.asarray(cash, float)
    ff, ft, fa, fr = [], [], [], []
    for k in range(C):
        if k == rep:
            continue
        need = -delta[k] - max(held_cash[k], 0.0)
        if need > 1e-12:
            rate = fx[rep] / fx[k]                         # units of k per unit of rep
            a_rep = need / (rate * (1.0 - fx_cost))
            ff.append(rep)
            ft.append(k)
            fa.append(a_rep)
            fr.append(rate)
            delta[rep] -= a_rep
            delta[k] += need
    bought = float(units @ pr) if len(rows) else 0.0
    spent = float(-(delta @ fx))
    return TradePlan(as_of=int(as_of), status='reinvest', method='reinvest', ncur=C,
                     buy_rows=rows, buy_units=units, buy_price=pr, buy_cash=cp, buy_ccy=cc,
                     sell_cohort=zi, sell_row=zi, sell_units=z, sell_dq=z, sell_price=z,
                     sell_cash=z, sell_ccy=zi, fx_from=np.array(ff, np.int64),
                     fx_to=np.array(ft, np.int64), fx_amount=np.array(fa, float),
                     fx_rate=np.array(fr, float), fx_cost_rate=float(fx_cost), cost=c,
                     cash_delta=delta,
                     diagnostics=dict(amount=float(amount), budget=float(budget), bought=bought,
                                      # third review m7: what is not spent (reporting cash at
                                      # spot), so clips, skipped buckets, the turnover cap and
                                      # the FX sizing's leftover all show
                                      spent=spent, unplaced=float(max(float(amount) - spent, 0.0)),
                                      clipped=float(clipped),
                                      by_bucket={'|'.join(map(str, k)): float(v) for k, v in by_bucket.items()},
                                      buckets_skipped=sorted('|'.join(map(str, k)) for k in saa
                                                             if k not in rows_by)))
