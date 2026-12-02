"""Cells of ``Path[s].Supplier``: a toy Cell-modelled asset that hands rows to the portfolio.

A small amortising loan pool (level-payment loans, a constant prepayment rate given as an
input) funds two sequential tranches (senior / junior, fixed coupons).  The cash flows are
computed by Cells month by month (pool balance, interest, scheduled and prepaid principal, a
waterfall); the hand-off to the portfolio is a ``FlowBook`` (ARCHITECTURE 3, 4.2; INTERFACES
"Cell-modelled assets"): receipts per unit R[row, month], values per unit V[row, node] (the
remaining tranche flows discounted on the market observed at the node: no look-ahead) and risk
K[row, node, j] at decision nodes (revaluation on shocked markets).  The ABS model proper is
rebuilt separately (``experiments/abs2``); this supplier exists to test the contract.
"""


def bal(i, m):
    """Pool balance per unit of original face after month m of a deal issued at close i."""
    if m <= i:
        return 1.0
    return bal(i, m - 1) - sched_prin(i, m) - prepay(i, m)


def pay(i):
    n = supplier['term']
    r = supplier['loan_rate'] / 12.0
    return r / (1.0 - (1.0 + r) ** -n)


def interest(i, m):
    return bal(i, m - 1) * supplier['loan_rate'] / 12.0 if m > i else 0.0


def sched_prin(i, m):
    if m <= i or m - i > supplier['term']:
        return 0.0
    return min(bal(i, m - 1), pay(i) - interest(i, m))


def prepay(i, m):
    if m <= i:
        return 0.0
    smm = 1.0 - (1.0 - supplier['cpr']) ** (1.0 / 12.0)
    return (bal(i, m - 1) - sched_prin(i, m)) * smm


def tranche_bal(i, m, j):
    """Balance of tranche j (0 senior, 1 junior) after month m, per unit of its own face."""
    if m <= i:
        return 1.0
    return tranche_bal(i, m - 1, j) - tranche_prin(i, m, j)


def tranche_prin(i, m, j):
    """Sequential principal: the pool's principal goes to the senior first."""
    face = supplier['senior'] if j == 0 else 1.0 - supplier['senior']
    prin = sched_prin(i, m) + prepay(i, m)
    if j == 0:
        return min(tranche_bal(i, m - 1, 0), prin / face)
    left = prin - (tranche_bal(i, m - 1, 0) - tranche_bal(i, m, 0)) * supplier['senior']
    return min(tranche_bal(i, m - 1, 1), max(left, 0.0) / face)


def tranche_cash(i, m, j):
    """Cash per unit of tranche j's face in month m: coupon on the opening balance + principal."""
    if m <= i:
        return 0.0
    cpn = supplier['coupons'][j] / 12.0
    return tranche_bal(i, m - 1, j) * cpn + tranche_prin(i, m, j)


def receipts_table(i):
    """R[tranche, month] of a deal issued at close i (months 0..horizon-1)."""
    out = np.zeros((2, horizon))
    for m in range(i + 1, horizon):
        for j in (0, 1):
            out[j, m] = tranche_cash(i, m, j)
    return out


def value_at(i, node, shock):
    """Value per unit of each tranche at ``node`` under ``shock``: remaining flows (months >=
    node) discounted on the tranche's role, flows of month m paid at node m + 1."""
    R = receipts_table(i)
    c = Market[node, shock].context()
    k = Scenarios.set_info().role_index[supplier['disc']]
    out = np.zeros(2)
    for m in range(max(node, i + 1), horizon):
        df = c.df_month(k, m + 1 - node)
        out += R[:, m] * df
    return out


def flowbook(i):
    """The hand-off: a FlowBook of the deal issued at close i (two rows)."""
    R = receipts_table(i)
    N = n_nodes
    V = np.full((2, N), np.nan)
    for node in range(i + 1, N):
        V[:, node] = value_at(i, node, -1)
    labs = tuple(supplier['risk_labels'])
    js = [Scenarios.shock_index(x) for x in labs]
    K = np.full((2, N, len(js)), np.nan)
    for node in risk_nodes:
        if node > i:
            base = V[:, node]
            for q, j in enumerate(js):
                K[:, node, q] = value_at(i, node, j) - base
    con = [dict(type='FLOWS', family='ABS', label=f'toy ABS {i} senior', issuer=f'SPV{i}',
                rating='AA', sector='SPV', liq_rank=40),
           dict(type='FLOWS', family='ABS', label=f'toy ABS {i} junior', issuer=f'SPV{i}',
                rating='BBB', sector='SPV', liq_rank=45)]
    return assetlib.FlowBook(con, ('USD', 'USD'), R, V, conv, K=K, k_labels=labs,
                             source=f'Supplier[{s}] deal {i}')


def opening_rows():
    """Rows held at the opening (a deal issued before t0 is modelled as issued at close -1)."""
    return flowbook(-1)


def candidates(dm):
    """Rows offered at close dm: a new deal issued at dm, or 0 (none)."""
    return flowbook(dm) if dm in supplier['offer_months'] else 0
