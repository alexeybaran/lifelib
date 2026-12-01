"""Representation (b): Bond[i, part] scalar Cells, collected over i; Book assembles the matrices.

Spaces: Data (contract terms), Market (curve), Bond[i, part=0] (collect over `ids`),
Book (assembly).  Inputs are numpy References, reassignable on a fresh exported/compiled instance.
"""
import math

import numpy as np

import book as B
from cells_b import book as f_book, bond as f_bond, bond_rows as f_rows, data as f_data, market as f_market


def _bond_outputs():
    return {'individual': {
        'r': {m: receipt(m) for m in months} if part <= 1 else {},
        'v': {d: value(d) for d in dates} if part % 2 == 0 else {},
        'k': {q: risk_q(q) for q in qs} if part % 3 == 0 else {}}}


def _rows_outputs():
    return {'individual': {'r': r_row() if part <= 1 else None,
                           'v': v_row() if part % 2 == 0 else None,
                           'k': k_row() if part % 3 == 0 else None}}


def _val_outputs():
    return {'individual': {'v': value_e(), 'k': {j: risk_e(j) for j in shocks}}}


def data_refs(c):
    return {'issue_arr': c['issue'], 'term_arr': c['term'], 'day_arr': c['day'],
            'coupon_arr': c['coupon'], 'zspread_arr': c['zspread']}


def market_refs(mkt):
    return {'curve': mkt['curve'], 'knots_arr': mkt['knots'], 'keys_arr': mkt['keys'],
            'valtime_arr': mkt['val_time'], 'tenor_months': B.TENOR_MONTHS}


def build_model(c, mkt, name='XUnitB'):
    import modelx as mx
    model = mx.new_model(name)
    data = model.new_space_from_module(f_data, name='Data', refs=data_refs(c))
    market = model.new_space_from_module(f_market, name='Market', refs=market_refs(mkt))
    bond = model.new_space_from_module(
        f_bond, name='Bond', formula=lambda i, part=0: None,
        refs={'Data': data, 'Market': market, 'math': math, 'bp': B.BP,
              'base_year': B.BASE_YEAR, 'base_days': B.BASE_DAYS,
              'months': tuple(range(B.MONTHS)), 'dates': tuple(range(B.NDATES)),
              'qs': tuple(range(B.NDATES * B.NSHOCK)), 'ids': tuple(range(len(c['issue'])))})
    bond.set_collect(over={'i': 'ids'}, outputs=_bond_outputs)
    # Val[i, e]: one valuation date e, derived from Bond (inherits its Cells, not its collect);
    # its domain `rows` is a Reference a driver may reassign (cohorts, live/dead subsets).
    val = model.new_space('Val', bases=bond, formula=lambda i, e: None,
                          refs={'rows': tuple(range(len(c['issue']))),
                                'shocks': tuple(range(B.NSHOCK))})
    val.new_cells('value_e', lambda: value(e))
    val.new_cells('risk_e', lambda j: risk(e, j))
    val.set_collect(over={'i': 'rows'}, outputs=_val_outputs)
    # BondRows[i, part]: tuned (b) -- windowed risk, whole-row numpy outputs (general collect path)
    rows_space = model.new_space('BondRows', bases=bond, formula=lambda i, part=0: None,
                                 refs={'np': np, 'n_months': B.MONTHS, 'n_dates': B.NDATES})
    rows_space.new_cells_from_module(f_rows)
    rows_space.set_collect(over={'i': 'ids'}, outputs=_rows_outputs)
    model.new_space_from_module(f_book, name='Book', refs={'Bond': bond, 'BondRows': rows_space,
                                                           'np': np})
    return model


def valuation(model, e):
    """V[:, e] and K[:, e, :] over model.Val.rows, from Val.collect(e) (driver-side assembly)."""
    val = model.Val
    rows = val.rows
    ind = val.collect(e).individual
    V = np.empty(len(rows))
    K = np.empty((len(rows), B.NSHOCK))
    for n, i in enumerate(rows):
        rec = ind[i]
        V[n] = rec.v
        K[n] = np.fromiter(rec.k.values(), np.float64, B.NSHOCK)
    return V, K


def set_inputs(model, c, mkt):
    """Bind a book and a market (live: before any calculation; export/compiled: fresh instance)."""
    for k, v in data_refs(c).items():
        setattr(model.Data, k, v)
    for k, v in market_refs(mkt).items():
        setattr(model.Market, k, v)
    model.Bond.ids = tuple(range(len(c['issue'])))
    model.Val.rows = tuple(range(len(c['issue'])))
    model.BondRows.ids = tuple(range(len(c['issue'])))
