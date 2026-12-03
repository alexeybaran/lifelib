"""Cells of ``Path[s].Supplier``: the ABS model on the core, handing tranches to the portfolio
through the supplied-rows contract (``FlowBook``: R, E, V, K) and nothing else.

The supplier reads the core's market only (``Market[v, shock]``, the path's child: the same
contexts as every other asset and the liabilities).  Each deal is an item ``Deal[i]``
(``cells_deal``), collected over the deals of the path (``deal_dom``) and released once its
tables are out; each node of a deal is an item ``Deal[i].Node[a]`` (``cells_node``), collected
and released likewise; each view of a node owns a waterfall ``View[x]`` released once its
flows are read.  The contract the portfolio calls: ``opening_rows()``, ``candidates(dm)``
(``flowbook(i)`` for any deal).

References: ``Market``, ``Scenarios``, ``Deal`` (child), ``assetlib``, ``amk``
(abslib.market), ``atr`` (abslib.tranches), ``apool`` (abslib.pool), ``api`` (loanlib.api),
``np``, ``math``, ``T`` (deal terms), ``absp`` (the ABS inputs: market, tranches, behaviour,
spread mode, risk nodes, labels), ``deals`` {id: static deal spec}, ``horizon``, ``n_nodes``,
``conv``, ``nw``, ``lag``.
"""


def info():
    return Scenarios.set_info()


def roles():
    """(index role, mortgage role) codes of the scenario set."""
    return amk.roles(info(), absp['market'])


def obs(m):
    """(mr, idx) observed at core node m of this path; past the last node of the model, the
    forward values seen at the last node (only realised receipts after the horizon read them,
    and those are not handed over)."""
    L = n_nodes - 1
    ki, km = roles()
    if m <= L:
        return amk.observed(Market[m, -1].context(), ki, km, absp['market'])
    mr, idx = amk.forward(Market[L, -1].context(), ki, km, absp['market'],
                          np.array([m - L], dtype=np.int64))
    return (float(mr[0]), float(idx[0]))


def rate_shocks():
    """Shock indices of the risk columns that move the ABS's rates (the deal currency's key
    rates and parallel): the flows are re-projected under each."""
    return tuple(Scenarios.shock_index(x) for x in absp['rate_labels'])


def spread_plan():
    """Risk plan of the spread columns: the flows do not depend on credit spreads, so the leg
    kernel's analytic risk on the base flows is the tranche's (zero in spread mode 'held')."""
    return assetlib.RiskPlan(tuple(Scenarios.shock_list[Scenarios.shock_index(x)]
                                   for x in absp['spread_labels']), info())


def k_labels():
    return tuple(absp['rate_labels']) + tuple(absp['spread_labels'])


def deal_dom():
    """Deals of this path: every deal whose cut-off node is a node of the model."""
    return tuple(i for i in sorted(deals) if deals[i]['N0'] <= n_nodes - 1)


def tables():
    """{deal: its tables} (R, V, E, K, L, zs, coupons): each deal's item released once out."""
    return Deal.collect().individual


def flowbook(i):
    """The hand-off: the tranches of deal i as FlowBook rows (per unit of original face)."""
    d = tables()[i]
    cons = atr.contracts(i, T.tr_names, absp['tranche']['rating'], absp['tranche'])
    for j, c in enumerate(cons):
        c['zs'] = float(d.zs[j])
        c['coupon'] = float(d.coupons[j])
    # maturity: the deal's legal final month (its month nw - 1: the last month a loan can pay),
    # stated, never read from the realised receipts (core change 2: no look-ahead)
    last = np.full(len(cons), deals[i]['N0'] + nw - 2, dtype=np.int64)
    return assetlib.FlowBook(cons, (absp['market']['ccy'],) * len(cons), d.R, d.V, conv,
                             K=d.K, k_labels=k_labels(), source=f'ABS deal {i}', E=d.E,
                             last=last, L=d.L)


def opening_rows():
    """Rows held at the opening: the opening deals' tranches, deal by deal."""
    ids = [i for i in deal_dom() if deals[i]['kind'] == 'opening']
    return assetlib.flowbook.concat([flowbook(i) for i in ids])


def candidates(dm):
    """Rows offered at the close of month dm: the tranches of the deal issued at node dm + 1,
    or 0 (none)."""
    if dm in deals and deals[dm]['kind'] == 'new' and dm in deal_dom():
        return flowbook(dm)
    return 0


def resupply(keys):
    """The rows named by ``keys`` ((deal, tranche) per row, the contracts' ``supply_key``) on
    this path: what a run opening here from a run on another path holds (core change 4)."""
    return assetlib.flowbook.concat([assetlib.flowbook.take(flowbook(d), [j]) for d, j in keys])
