"""X-SKEL walking skeleton: fixed-rate bonds + MYGA_US_SEC liabilities in one modelx model.

Adapted copy of lifelib's ``dv01_sec/model.py`` (the library is not edited).  Differences from
dv01_sec, each needed by the skeleton:

* ``scen_id == 0`` is a deterministic path: the forwards of the initial curve
  (``ESG.P_t_T_path(i, j, 0) = P(0, j) / P(0, i)``); the key checks admit 0.
* ``Market`` gets ``df_curve(n)``: the vector ``[price(as_of + k) for k in 0..n]``.
* ``Actual``'s collect declaration also outputs ``sum.net_cf[t]`` for every month of the
  horizon (dv01_sec's outputs only the openings), and ``opening_months`` holds every
  decision close + 1, not (0, 12, 24).
* ``Valuation.collect_history`` is True: Valuation items read their openings from
  ``Actual.collect(scen_id)``.

New Spaces: ``Strategy`` (static: rule parameters), ``Liabilities[s]``, ``Assets[s]``,
``Portfolio[s]`` (cell sources in liabilities.py, assets.py, portfolio.py).
"""
import math
import pathlib
from pathlib import Path

import numpy as np
import pandas as pd

import lifelib
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import (
    actual, contract, market, valuation)

from . import assets, kern, liabilities, portfolio

PRODUCT = Path(lifelib.__file__).parent / 'libraries' / 'uslib' / 'products' / 'fixed_deferred_annuity'
ECONOMIC = Path(lifelib.__file__).parent / 'libraries' / 'economic'
SHOCK_STEPS_FILE = 'dv01_sec/shock_steps.csv'
_DROPPED = ('scenario_rate', 'scenario_number', 'scenario_id')
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')


def _valuation_collect_outputs():
    """As dv01_sec: liability PV, and on the base curve the expected cash flows."""
    return {'sum': {'pv': liability_pv(), 'cf': {
        k: cashflow_at_offset(k) for k in projection_months(valuation_month)
    } if shock == -1 else {}}}


def _actual_collect_outputs():
    """dv01_sec's openings, plus the book's monthly net cash flow (X-SKEL addition)."""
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
    }, 'sum': {'net_cf': {t: net_cf(t) for t in projection_months}}}


def _shock_key_months():
    table = pd.read_csv(input_dir() / shock_steps_file)
    values = table['tenor_months']
    return values.tolist()


def _book_projection_end():
    months = 12 * (maturity_age - age_at_entry()) - duration_mth()
    return max(0, int(months.max()))


def _market_key(as_of_month, scen_id, shock=-1):
    if not 0 <= as_of_month <= ESG.step_size():
        raise ValueError('as_of_month is outside the generated ESG time grid')
    if not 0 <= scen_id <= ESG.scen_size():
        raise ValueError('scen_id must be 0 (deterministic) or a generated ESG path')
    return None


def _actual_point(idx, scen_id):
    if not 0 <= scen_id <= ESG.scen_size():
        raise ValueError('scen_id must be 0 (deterministic) or a generated ESG path')
    return None


def _valuation_point(valuation_month, idx, scen_id, shock=-1):
    if collect_history:
        return {'refs': {'act': Actual.collect(scen_id).individual[idx]}}
    return {'refs': {'act': Actual[idx, scen_id]}}


def _packaged_input_path():
    return pathlib.Path(lifelib.__file__).parent / 'libraries' / 'economic' / input_file


def _P_t_T_path(i, j, scen_id):
    """dv01_sec's path price; scen_id 0 is the deterministic forward path."""
    if scen_id == 0:
        return mkt_zcb(j) / mkt_zcb(i)
    return (mkt_zcb(j) / mkt_zcb(i)
            * math.exp(0.5 * (V_t_T(i, j) - V_t_T(0, j) + V_t_T(0, i))
                       - Ba_t_T(i, j) * float(x(i)[scen_id - 1])
                       - Bb_t_T(i, j) * float(y(i)[scen_id - 1])))


def _df_curve(n):
    """Discount factors P(as_of, as_of + k), k = 0..n, on this Market's curve (X-SKEL)."""
    out = np.empty(n + 1)
    for k in range(n + 1):
        out[k] = price(as_of_month + k)
    return out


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


def _liab_key(s):
    return None


def _assets_key(s):
    return None


def _portfolio_key(s):
    return {'refs': {'ue': Assets[s], 'liab': Liabilities[s]}}


# Strategy / run parameters (references of Strategy; settable on a fresh exported model)
STRATEGY = dict(
    floor_ratio=0.01,          # cash floor at a decision: 1% of the liability value
    init_capital_ratio=0.10,   # opening book: max(L(-1), 0) + 10% of first-year premium inflow
    cand_tenors=(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 20, 25, 30),
    cand_spreads=(0.0, 0.005, 0.01),
    cand_coupon_shifts=(-0.01,),  # par, par - 100bp, zero coupon -> 3 x 15 x 3 = 135
    select_tol=1e-9,
    max_tenor=361,             # df_curve length: 30 years + 1
)


def build_model(*, model_name='XSKEL', input_dir=None, n_open=200, seed=20261201,
                horizon=None):
    """The skeleton model.  ``input_dir`` holds the MYGA_US_SEC CSVs (and
    dv01_sec/shock_steps.csv); ``horizon`` (months) defaults to the book's projection end."""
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
    T = int(horizon or data.book_projection_end())
    closes = tuple(12 * d - 1 for d in range(0, (T - 1) // 12 + 1))   # -1, 11, ..., < T-1

    market_space = model.new_space_from_module(market, name='Market', formula=_market_key,
        refs={'ESG': esg, 'data': data, 'shock_bp': 1.e-4, 'np': np})
    market_space.absref(Market=market_space)
    market_space.new_cells('df_curve', _df_curve)
    common = {**sec_refs, 'data': data, 'ESG': esg, 'Market': market_space, 'np': np}
    actual_space = model.new_space_from_module(actual, name='Actual', formula=_actual_point,
        refs={**common, 'projection_months': tuple(range(T)),
              'opening_months': tuple(c + 1 for c in closes)})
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

    strategy = model.new_space('Strategy')
    for k, v in STRATEGY.items():
        setattr(strategy, k, v)
    strategy.new_cells('key_months', 'lambda: tuple(Data.shock_key_months())')
    strategy.Data = data

    liab = model.new_space_from_module(liabilities, name='Liabilities', formula=_liab_key,
        refs={'Actual': actual_space, 'Valuation': valuation_space, 'horizon': T,
              'closes': closes, 'np': np})
    asp = model.new_space_from_module(assets, name='Assets', formula=_assets_key,
        refs={'Market': market_space, 'kern': kern, 'np': np, 'Strategy': strategy,
              'n_open': n_open, 'seed': seed})
    pf = model.new_space_from_module(portfolio, name='Portfolio', formula=_portfolio_key,
        refs={'Assets': asp, 'Liabilities': liab, 'Market': market_space, 'kern': kern,
              'np': np, 'Strategy': strategy, 'ue': None, 'liab': None, 'horizon': T,
              'closes': closes})
    # candidate Cells are uncached: unselected candidates must leave nothing behind
    for name in ('candidates', 'candidate_value', 'candidate_risk'):
        asp.cells[name].is_cached = False
    return model
