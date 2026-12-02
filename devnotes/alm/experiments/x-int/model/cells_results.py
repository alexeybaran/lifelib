"""Cells of ``Results[scen_id]``: reporting over the run (reads Portfolio, Liabilities)."""


def month_row(t):
    p = pfo
    c = p.cash(t)
    pl = p.trades(t)
    sold = 0.0
    for d, x in pl['dq'].items():
        if d in p.qty(t - 1):
            sold += float(-x[x < 0].sum())
    return {
        't': t, 'date': int(p.ctx(t).date), 'cash_usd': float(c[0]), 'cash_eur': float(c[1]),
        'receipts_usd': float(p.receipts(t)[0]), 'receipts_eur': float(p.receipts(t)[1]),
        'liab_payment': float(p.liab_payment(t)[0]), 'vm': [float(x) for x in p.vm(t)],
        'call_pre': [float(x) for x in p.call_pre(t)], 'coll': [float(x) for x in p.coll(t)],
        'mv': [float(x) for x in p.mv(t)], 'value': p.value(t),
        'liquidity_pre': p.liquidity_pre(t), 'units_sold': sold, 'cost': float(pl['cost']),
        'shortfall': p.shortfall(t), 'decision': bool(p.is_decision(t)),
        'live_packages': p.live_packages(t), 'live_flows': p.live_flows(t),
        'cohorts': len(p.qty(t)),
        'id_cash': [float(x) for x in p.id_cash(t)], 'id_units': p.id_units(t),
        'id_value': p.id_value(t), 'id_parts': p.id_parts(t), 'id_coll': p.id_collateral(t)}


def decision_row(t):
    p = pfo
    r = p.rebalance(t)
    return {'t': t, 'liab_value': float(lia.value(t, -1)), 'floor': float(r['floor']),
            'buffer': float(r['buffer']), 'stressed_dmtm_up': [float(x) for x in p.stressed_dmtm(t, 1)],
            'stressed_dmtm_down': [float(x) for x in p.stressed_dmtm(t, -1)],
            'budget': float(r['budget']), 'sold_for_floor': float(r['sale']['raised']),
            'gap_pre': [float(x) for x in r['gap_pre']], 'gap_post': [float(x) for x in r['gap_post']],
            'fx_delta_pre': float(r['fx_delta_pre']), 'n_offered': int(r['n_offered']),
            'n_selected': len(r['rows']), 'units': [float(x) for x in r['units']],
            'rows': [int(x) for x in r['rows']]}


def by_family(t):
    """Value by (family, currency) of the positions after month t (USD)."""
    p = pfo
    out = {}
    q = p.qty(t)
    for d in q:
        for k, v in pf.value_by_family(p.cohort(d), q[d], p.val(d, t)).items():
            key = f'{k[0]}.{CCYS[k[1]]}'
            out[key] = out.get(key, 0.0) + v
    return out
