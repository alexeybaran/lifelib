"""X-LIAB liability model: an adapted copy of lifelib's dv01_sec (the library is not edited).

Spaces: ``Data``, ``ESG``, ``Market[as_of_month, scen_id, shock]``, ``Actual[idx, scen_id]``,
``Valuation[valuation_month, idx, scen_id, shock]`` (dv01_sec's, one item per policy, close and
curve) and ``ValuationK[valuation_month, idx, scen_id, group]`` (the same formulas, every shock of
a group inside one item: ``transform.py``).  Differences from dv01_sec:

* ``scen_id == 0`` is the deterministic forward path (as X-SKEL).
* ``Market``'s shock indexes ``SHOCKS`` (12 keys, 5 keys, parallel, +10 bp, -1 bp); for the 12
  keys the arithmetic is dv01_sec's.
* ``Actual``'s collect outputs the openings after every close of ``CLOSES``; Valuation items
  read them (``collect_history``), as X-SKEL's do.
* ``Valuation`` and ``ValuationK`` collect: ``sum.pv`` (and per shock for ValuationK) and, on
  the base curve, the book's expected cash flows ``sum.cf``, as dv01_sec.
"""
import math
import pathlib
from pathlib import Path

import numpy as np
import pandas as pd

import lifelib
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import (
    actual, contract, valuation)

from . import market, transform

PRODUCT = Path(lifelib.__file__).parent / 'libraries' / 'uslib' / 'products' / 'fixed_deferred_annuity'
ECONOMIC = Path(lifelib.__file__).parent / 'libraries' / 'economic'
SHOCK_STEPS_FILE = 'dv01_sec/shock_steps.csv'
_DROPPED = ('scenario_rate', 'scenario_number', 'scenario_id')
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')

K12 = (12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 180, 240)   # dv01_sec/shock_steps.csv
K5 = (24, 60, 120, 240, 360)                                  # owner's five keys
BP = 1.e-4
# shock id -> (key months, node, bp); node -1 = parallel
SHOCKS = (tuple((K12, i, BP) for i in range(12))                 # 0..11   12 keys, +1 bp
          + tuple((K5, i, BP) for i in range(5))                 # 12..16  5 keys, +1 bp
          + ((K5, -1, BP),)                                      # 17      parallel +1 bp
          + tuple((K5, i, 10 * BP) for i in range(5))            # 18..22  5 keys, +10 bp
          + tuple((K5, i, -BP) for i in range(5))                # 23..27  5 keys, -1 bp
          + ((K5, -1, 10 * BP), (K5, -1, -BP)))                  # 28, 29  parallel +10, -1 bp
S12 = tuple(range(0, 12))
S5 = tuple(range(12, 17))
PAR = 17
S5_10 = tuple(range(18, 23))
S5_M = tuple(range(23, 28))
# ValuationK groups: shocks valued inside one item, at most 5 (cache width 6 with the base)
GROUPS = (S5,                                 # 0: the five keys (the production case)
          S12[:5], S12[5:10],                 # 1, 2: twelve keys
          S12[10:] + (PAR, 28, 29),           # 3: twelve keys; parallel +1, +10, -1 bp
          S5_10,                              # 4: five keys, +10 bp
          S5_M,                               # 5: five keys, -1 bp
          (PAR,))                             # 6: parallel only
CLOSES = tuple(12 * d - 1 for d in range(42))  # -1, 11, ..., 491: X-SKEL's 42 closes


def _valuation_collect_outputs():
    return {'sum': {'pv': liability_pv(), 'cf': {
        k: cashflow_at_offset(k) for k in projection_months(valuation_month)
    } if shock == -1 else {}}}


def _valuationk_collect_outputs():
    return {'sum': {'pv': {j: liability_pv(j) for j in shock_positions()},
                    'cf': {k: cashflow_at_offset(-1, k) for k in projection_months(valuation_month)}}}


def _valuationk_collect_outputs_jlast():
    return {'sum': {'pv': {j: liability_pv(j) for j in shock_positions()},
                    'cf': {k: cashflow_at_offset(k, -1) for k in projection_months(valuation_month)}}}


def _actual_collect_outputs():
    return {'individual': {
        'pols_if_open': {t: pols_if_open(t) for t in opening_months},
        'av_pp_open': {t: av_pp_open(t) for t in opening_months},
        'mgsv_pp_open': {t: mgsv_pp_open(t) for t in opening_months},
        'prem_accum_gmir_pp_open': {t: prem_accum_gmir_pp_open(t) for t in opening_months},
        'interest_credited_pp_open': {t: interest_credited_pp_open(t) for t in opening_months},
        'interest_credited_pp_prev_anniv_open': {
            t: interest_credited_pp_prev_anniv_open(t) for t in opening_months},
        'free_wd_allow_open': {t: free_wd_allow_open(t) for t in opening_months},
        'free_wd_remain_open': {t: free_wd_remain_open(t) for t in opening_months},
        'tax_basis_pp_open': {t: tax_basis_pp_open(t) for t in opening_months},
        'credit_rate_open': {t: credit_rate_open(t) for t in opening_months},
        'mva_ref_yield_locked_open': {t: mva_ref_yield_locked_open(t) for t in opening_months},
    }}


def _shock_key_months():
    return [12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 180, 240]   # K12 (dv01_sec's file)


def _book_projection_end():
    months = 12 * (maturity_age - age_at_entry()) - duration_mth()
    return max(0, int(months.max()))


def _market_key(as_of_month, scen_id, shock=-1):
    if not 0 <= as_of_month <= ESG.step_size():
        raise ValueError('as_of_month is outside the generated ESG time grid')
    if not 0 <= scen_id <= ESG.scen_size():
        raise ValueError('scen_id must be 0 (deterministic) or a generated ESG path')
    if not -1 <= shock < len(shock_table):
        raise ValueError('shock must be -1 or an index of shock_table')
    return None


def _actual_point(idx, scen_id):
    if not 0 <= scen_id <= ESG.scen_size():
        raise ValueError('scen_id must be 0 (deterministic) or a generated ESG path')
    return None


def _valuation_point(valuation_month, idx, scen_id, shock=-1):
    if collect_history:
        return {'refs': {'act': Actual.collect(scen_id).individual[idx]}}
    return {'refs': {'act': Actual[idx, scen_id]}}


def _valuationk_point(valuation_month, idx, scen_id, group=0):
    if collect_history:
        return {'refs': {'act': Actual.collect(scen_id).individual[idx]}}
    return {'refs': {'act': Actual[idx, scen_id]}}


def _packaged_input_path():
    return pathlib.Path(lifelib.__file__).parent / 'libraries' / 'economic' / input_file


def _P_t_T_path(i, j, scen_id):
    """dv01_sec's path price; scen_id 0 is the deterministic forward path (X-SKEL)."""
    if scen_id == 0:
        return mkt_zcb(j) / mkt_zcb(i)
    return (mkt_zcb(j) / mkt_zcb(i)
            * math.exp(0.5 * (V_t_T(i, j) - V_t_T(0, j) + V_t_T(0, i))
                       - Ba_t_T(i, j) * float(x(i)[scen_id - 1])
                       - Bb_t_T(i, j) * float(y(i)[scen_id - 1])))


# ---- ValuationK's own Cells (sources; the rest come from transform.transform) ----
K_MARKET = '''def market(j):
    """The curve of shock position j of this item's group (-1: the base curve)."""
    if j < 0:
        return Market(valuation_month + 1, scen_id, -1)
    return Market(valuation_month + 1, scen_id, shock_groups[group][j])
'''

K_POSITIONS = '''def shock_positions():
    """-1 (base) and the positions of this item's group."""
    return tuple(range(-1, len(shock_groups[group])))
'''

K_PV_DISC = '''def pv_disc(j):
    """The base curve's cash flows discounted on curve j (dv01_sec's CS01 numerator)."""
    total = 0.0
    for k in range(remaining_months()):
        total += cashflow_at_offset(k, -1) * discount_factor(k, j)
    return total
'''

K_REACT = '''def react_month(j):
    """The first month t >= t_entry() in which a quote the projection can read on curve j
    differs from the base curve's; proj_len() if there is none.  The quotes of month t:
    the competitor rate (market_rate), the MVA reference yield (mva_ref_yield), the renewal
    quote at the month the rate in force was declared (credit_rate) and the MVA fixing at
    the start of the guarantee period in force (mva_ref_yield_locked)."""
    m = market(j)
    start = t_entry()
    end = proj_len()
    n12 = 12 * guar_period()
    renewal_tenor = 12 if is_annual_redeclare() else 60
    for t in range(start, end):
        if not is_active(t):
            continue
        if m.rate_differs(competitor_tenor(t), t):
            return t
        if m.rate_differs(mva_term_months(t), t):
            return t
        if duration_mth(t) >= n12:
            r = redeclare_month(t) - duration_mth_init()
            if r >= start and m.rate_differs(renewal_tenor, r):
                return t
        if gp_index(t) > 1:
            g = gp_start_month(t) - duration_mth_init()
            if g >= start and m.rate_differs(60, g):
                return t
    return end
'''


def _copy_esg(model):
    import modelx as mx
    source = mx.read_model(ECONOMIC / 'CashValue_ME_G2PP', name=model.name + 'ESGSource')
    try:
        esg = source.ESG.copy(model, 'ESG')
    finally:
        source.close()
    esg.math = math
    esg.lifelib = lifelib
    esg.pathlib = pathlib
    esg.input_path.formula = _packaged_input_path
    esg.new_cells('P_t_T_path', _P_t_T_path)
    esg.param_table()
    esg.curve_knots()
    return esg


def _sec_data(model, source_path):
    import modelx as mx
    source = mx.read_model(source_path, name=model.name + 'InputSource')
    try:
        data = source.Data.copy(model, 'Data')
        projection = source.Projection
        formulas = {name: cell.formula.source for name, cell in projection.cells.items()
                    if name not in _DROPPED}
        refs = {name: getattr(projection, name) for name in projection.refs
                if not name.startswith('__') and name not in ('data', 'idx')}
    finally:
        source.close()
    data.maturity_age = refs['maturity_age']
    data.shock_steps_file = SHOCK_STEPS_FILE
    data.new_cells('shock_key_months', _shock_key_months)
    data.new_cells('book_projection_end', _book_projection_end)
    return data, formulas, refs


def _install(space, sec_formulas):
    for name, source in sec_formulas.items():
        if name not in space.cells:
            space.new_cells(name, source)
    space.new_cells('contract_net_cf', sec_formulas['net_cf'])


def build_model(*, model_name='XLIAB', input_dir=None, with_k=True, guard=True, k_layout='jfirst'):
    """``k_layout``: 'jlast' (cells (t, j): caches [t][j], market looked up by j) or 'jfirst'
    (cells (j, t): caches [j][t], one contiguous row per curve, market Cells pinned per
    shock position)."""
    import modelx as mx
    model = mx.new_model(model_name)
    try:
        data, sec_formulas, sec_refs = _sec_data(model, PRODUCT / 'MYGA_US_SEC')
        model.path = Path(input_dir or PRODUCT).resolve() / 'MYGA_US_SEC'
        esg = _copy_esg(model)
    except BaseException:
        model.close()
        raise
    for table in TABLES:
        getattr(data, table)()

    market_space = model.new_space_from_module(market, name='Market', formula=_market_key,
        refs={'ESG': esg, 'data': data, 'shock_table': SHOCKS, 'np': np})
    market_space.absref(Market=market_space)
    common = {**sec_refs, 'data': data, 'ESG': esg, 'Market': market_space, 'np': np}
    actual_space = model.new_space_from_module(actual, name='Actual', formula=_actual_point,
        refs={**common, 'projection_months': tuple(range(36)),
              'opening_months': tuple(c + 1 for c in CLOSES)})
    valuation_space = model.new_space_from_module(valuation, name='Valuation',
        formula=_valuation_point, refs={**common, 'Actual': actual_space, 'act': None,
                                        'collect_history': True})
    for space in (actual_space, valuation_space):
        space.new_cells_from_module(contract)
    valuation_space.new_cells('point_indices', actual_space.cells['point_indices'].formula.source)
    _install(actual_space, sec_formulas)
    _install(valuation_space, sec_formulas)
    valuation_space.set_collect(
        over={'idx': valuation_space.point_indices}, outputs=_valuation_collect_outputs)
    actual_space.set_collect(
        over={'idx': actual_space.point_indices}, outputs=_actual_collect_outputs)

    if with_k:
        sources = {name: cell.formula.source for name, cell in valuation_space.cells.items()}
        jf = k_layout == 'jfirst'
        npos = max(len(g) for g in GROUPS)
        new, dep = transform.transform(sources, guard=guard, j_first=jf,
                                       pin_positions=npos if jf else 0)
        new['market'] = K_MARKET
        if jf:
            new['market_b'] = 'def market_b():\n    return Market(valuation_month + 1, scen_id, -1)\n'
            for p_ in range(npos):
                new[f'market_{p_}'] = (f'def market_{p_}():\n    g = shock_groups[group]\n'
                                       f'    return Market(valuation_month + 1, scen_id, g[{p_}] if {p_} < len(g) else -1)\n')
            new['pv_disc'] = K_PV_DISC.replace('cashflow_at_offset(k, -1) * discount_factor(k, j)',
                                               'cashflow_at_offset(-1, k) * discount_factor(j, k)')
        new['shock_positions'] = K_POSITIONS
        new.setdefault('pv_disc', K_PV_DISC)
        new['react_month'] = K_REACT
        vk = model.new_space('ValuationK', formula=_valuationk_point)
        for name, src in new.items():
            vk.new_cells(name, src)
        for name, value in {**common, 'Actual': actual_space, 'act': None,
                            'collect_history': True, 'shock_groups': GROUPS,
                            'restart': True}.items():
            setattr(vk, name, value)
        vk.set_collect(over={'idx': vk.point_indices}, outputs=(
            _valuationk_collect_outputs if jf else _valuationk_collect_outputs_jlast))
        model._xliab_market_cells = sorted(dep)
    return model
