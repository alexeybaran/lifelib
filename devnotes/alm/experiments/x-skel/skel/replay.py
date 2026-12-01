"""Independent trade replay: plain Python, no modelx, no kern.

Inputs (``driver.trade_log``): the opening units and cash, every cohort's contract terms
(issue, maturity, coupon, frequency), every month's trade plan (units bought/sold and the price
used), the cash accumulation factors and the liability payments.  The replay rebuilds each
bond's cash flows from its terms with its own loop, rolls cash and units forward month by
month in the model's stated order (accrue, receipts, payments, trades, redemptions) and returns
the closing cash and units, which the test compares with the model's.
"""


def flows(issue, maturity, coupon, freq):
    """{month: amount} per unit of face; a flow at time tau is received in month tau - 1."""
    out = {}
    if freq > 0:
        tau = maturity
        while tau > issue:
            out[tau - 1] = out.get(tau - 1, 0.0) + coupon * freq / 12.0
            tau -= freq
    out[maturity - 1] = out.get(maturity - 1, 0.0) + 1.0
    return out


def replay(log):
    T = log['T']
    books = {}
    for d, b in log['books'].items():
        books[d] = [flows(int(b['issue']), int(m), float(c), int(f))
                    for m, c, f in zip(b['maturity'], b['coupon'], b['freq'])]
    units = {d: [float(x) for x in u] for d, u in log['opening_qty'].items()}
    cash = float(log['cash0'])
    for t in range(T):
        cash *= log['acc'][t]
        rec = 0.0
        for d, u in units.items():
            fl = books[d]
            for i, q in enumerate(u):
                if q:
                    rec += q * fl[i].get(t, 0.0)
        cash += rec
        cash -= log['payment'][t]
        for d, (dq, price) in log['trades'].get(t, {}).items():
            if d not in units:
                units[d] = [0.0] * len(dq)
            u = units[d]
            for i in range(len(dq)):
                if dq[i]:
                    u[i] += float(dq[i])
                    cash -= float(dq[i]) * float(price[i])
        # redemptions: a row whose last flow month is t is extinguished
        for d, u in list(units.items()):
            b = log['books'][d]
            for i in range(len(u)):
                if int(b['maturity'][i]) - 1 <= t:
                    u[i] = 0.0
            if not any(u):
                del units[d]
    return cash, units


def compare(log, balance, rtol=1e-9):
    """Closing cash relative to the balance (closing market value); units relative to max(|units|, 1)."""
    cash, units = replay(log)
    model_cash = float(log['closing_cash'])
    scale = max(abs(balance), 1.0)
    worst_units = 0.0
    keys = set(units) | set(k for k, v in log['closing_qty'].items() if any(v))
    for d in keys:
        a = units.get(d, [0.0] * len(log['closing_qty'].get(d, [])))
        b = log['closing_qty'].get(d, [0.0] * len(a))
        for x, y in zip(a, b):
            worst_units = max(worst_units, abs(x - y) / max(abs(y), 1.0))
    return {'replay_cash': cash, 'model_cash': model_cash,
            'cash_rel_err': abs(cash - model_cash) / scale, 'units_rel_err': worst_units,
            'cohorts_replay': sorted(units), 'cohorts_model': sorted(log['closing_qty']),
            'ok': abs(cash - model_cash) / scale <= rtol and worst_units <= rtol}
