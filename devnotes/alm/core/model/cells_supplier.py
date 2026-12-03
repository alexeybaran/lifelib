"""Cells of ``Path[s].Supplier``: a toy Cell-modelled asset that hands rows to the portfolio.

A small amortising loan pool (level-payment loans) funds two sequential tranches (senior /
junior, fixed coupons).  Prepayment is **path-dependent**: the annual rate is
``cpr + cpr_beta x (loan_rate - r)``, r the one-month rate observed at the start of the month
(clipped to [0, 0.6]), so a falling rate path prepays faster.  The cash flows are computed by
Cells month by month (pool balance, interest, scheduled and prepaid principal, a waterfall).

Every Cell is **as of a node** ``n``: months before ``n`` use the realised rates (observed at
nodes <= n), later months the forward rates of the market observed at node n (under shock
``shock``).  The realised path is ``n = REAL``.  The hand-off is a ``FlowBook`` (INTERFACES
"Cell-modelled assets"): realised receipts R[row, month] (as of REAL: read month by month as
they are received), expected receipts E[row, node, month] and values V[row, node] as of each
node, risk K[row, node, j] at decision nodes (expected flows re-projected on the shocked market
and discounted on it): nothing supplied at a node depends on the path after it (review
finding 7).  The ABS model proper is rebuilt separately (``experiments/abs2``).
"""


def REAL():
    """The as-of node of the realised path (after every month)."""
    return n_nodes + 1


def disc_role():
    return Scenarios.set_info().role_index[supplier['disc']]


def short_rate(m):
    """The one-month rate (continuous, annual) on the deal's discount role observed at node m
    (the start of month m): the realised rate driving month m's prepayment."""
    return fwd_rate(m, -1, m)


def fwd_rate(n, shock, m):
    """Forward rate for month m (node m to m + 1) as of node n under ``shock``."""
    c = Market[n, shock].context()
    k = disc_role()
    return 12.0 * float(np.log(c.df_month(k, m - n) / c.df_month(k, m + 1 - n)))


def smm(n, shock, m):
    """Monthly prepayment rate of month m as of node n."""
    r = short_rate(m) if m <= n else fwd_rate(n, shock, m)
    cpr = supplier['cpr'] + supplier.get('cpr_beta', 0.0) * (supplier['loan_rate'] - r)
    cpr = min(max(cpr, 0.0), 0.6)
    return 1.0 - (1.0 - cpr) ** (1.0 / 12.0)


def bal(i, n, shock, m):
    """Pool balance per unit of original face after month m of a deal issued at close i."""
    if m <= i:
        return 1.0
    return bal(i, n, shock, m - 1) - sched_prin(i, n, shock, m) - prepay(i, n, shock, m)


def pay(i):
    n_ = supplier['term']
    r = supplier['loan_rate'] / 12.0
    return r / (1.0 - (1.0 + r) ** -n_)


def interest(i, n, shock, m):
    return bal(i, n, shock, m - 1) * supplier['loan_rate'] / 12.0 if m > i else 0.0


def sched_prin(i, n, shock, m):
    if m <= i or m - i > supplier['term']:
        return 0.0
    return min(bal(i, n, shock, m - 1), pay(i) - interest(i, n, shock, m))


def prepay(i, n, shock, m):
    if m <= i:
        return 0.0
    return (bal(i, n, shock, m - 1) - sched_prin(i, n, shock, m)) * smm(n, shock, m)


def tranche_bal(i, n, shock, m, j):
    """Balance of tranche j (0 senior, 1 junior) after month m, per unit of its own face."""
    if m <= i:
        return 1.0
    return tranche_bal(i, n, shock, m - 1, j) - tranche_prin(i, n, shock, m, j)


def tranche_prin(i, n, shock, m, j):
    """Sequential principal: the pool's principal goes to the senior first."""
    face = supplier['senior'] if j == 0 else 1.0 - supplier['senior']
    prin = sched_prin(i, n, shock, m) + prepay(i, n, shock, m)
    if j == 0:
        return min(tranche_bal(i, n, shock, m - 1, 0), prin / face)
    left = prin - (tranche_bal(i, n, shock, m - 1, 0) - tranche_bal(i, n, shock, m, 0)) * supplier['senior']
    return min(tranche_bal(i, n, shock, m - 1, 1), max(left, 0.0) / face)


def tranche_cash(i, n, shock, m, j):
    """Cash per unit of tranche j's face in month m: coupon on the opening balance + principal."""
    if m <= i:
        return 0.0
    cpn = supplier['coupons'][j] / 12.0
    return tranche_bal(i, n, shock, m - 1, j) * cpn + tranche_prin(i, n, shock, m, j)


def receipts_table(i, n, shock):
    """Receipts [tranche, month] of a deal issued at close i, as of node n (months
    0..horizon-1; n = REAL(): the realised receipts)."""
    out = np.zeros((2, horizon))
    for m in range(i + 1, min(horizon, i + supplier['term'] + 1)):    # the deal's life
        for j in (0, 1):
            out[j, m] = tranche_cash(i, n, shock, m, j)
    return out


def value_at(i, node, shock):
    """Value per unit of each tranche at ``node`` under ``shock``: the flows expected as of
    the node (months >= node) discounted on the tranche's role, month m paid at node m + 1."""
    R = receipts_table(i, node, shock)
    c = Market[node, shock].context()
    k = disc_role()
    out = np.zeros(2)
    for m in range(max(node, i + 1), min(horizon, i + supplier['term'] + 1)):
        out += R[:, m] * c.df_month(k, m + 1 - node)
    return out


def flowbook(i):
    """The hand-off: a FlowBook of the deal issued at close i (two rows)."""
    R = receipts_table(i, REAL(), -1)
    N = n_nodes
    V = np.full((2, N), np.nan)
    E = np.full((2, N, horizon), np.nan)
    end = min(N, i + supplier['term'] + 2)          # nodes after the deal's last flow: 0
    for node in range(i + 1, end):
        V[:, node] = value_at(i, node, -1)
    V[:, end:] = 0.0
    for node in risk_nodes:
        if i < node < N:
            E[:, node, :] = receipts_table(i, node, -1)
    labs = tuple(supplier['risk_labels'])
    js = [Scenarios.shock_index(x) for x in labs]
    K = np.full((2, N, len(js)), np.nan)
    for node in risk_nodes:
        if i < node < N:
            base = V[:, node]
            for q, j in enumerate(js):
                K[:, node, q] = value_at(i, node, j) - base
    con = [dict(type='FLOWS', family='ABS', label=f'toy ABS {i} senior', issuer=f'SPV{i}',
                rating='AA', sector='SPV', liq_rank=40),
           dict(type='FLOWS', family='ABS', label=f'toy ABS {i} junior', issuer=f'SPV{i}',
                rating='BBB', sector='SPV', liq_rank=45)]
    return assetlib.FlowBook(con, ('USD', 'USD'), R, V, conv, K=K, k_labels=labs,
                             source=f'Supplier[{s}] deal {i}', E=E)


def opening_rows():
    """Rows held at the opening (a deal issued before t0 is modelled as issued at close -1)."""
    return flowbook(-1)


def candidates(dm):
    """Rows offered at close dm: a new deal issued at dm, or 0 (none)."""
    return flowbook(dm) if dm in supplier['offer_months'] else 0
