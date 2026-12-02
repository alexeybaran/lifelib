"""X-INT: one modelx model assembling the integrated core.

    Scenarios -> Market[as_of_month, scen_id, shock] (context) -> Assets[scen_id]
              -> Liabilities[scen_id] (dv01_sec MYGA_US_SEC, through the adapter)
              -> Portfolio[scen_id] (cohorts, cash per currency, collateral per netting set,
                 encumbrance, identity Cells; strategy rules as replaceable Cells)
              -> Results[scen_id]

The liability Spaces (Data, ESG, Actual, Valuation) are built as dv01_sec builds them
(adapted copy of X-SKEL's builder: openings at the decision closes, the summed monthly cash
flow as a collect output, Valuation on the collect route).  dv01_sec's ``Market`` keeps its
key (as_of_month, scen_id, shock) and the names ``price`` / ``rate`` its formulas call, but
its Cells read a ``MarketContext`` built by ``Scenarios`` (X-MKT), which the assets read too.
"""
import math
import pathlib
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.optimize

import lifelib
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import (
    actual, contract, valuation)

import almcore
from almcore import assetlib, marketlib as mkl, portfoliolib, scenariolib
from almcore.scenariolib import derived, g2pp, schema

from . import (cells_assets, cells_liabilities, cells_market, cells_portfolio, cells_results,
               universe as U)

PRODUCT = Path(lifelib.__file__).parent / 'libraries' / 'uslib' / 'products' / 'fixed_deferred_annuity'
ECONOMIC = Path(lifelib.__file__).parent / 'libraries' / 'economic'
SHOCK_STEPS_FILE = 'dv01_sec/shock_steps.csv'
_DROPPED = ('scenario_rate', 'scenario_number', 'scenario_id')
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')
STRESS_ID = 9001

# Risk columns (one list for assets and liabilities; liabilities use 0..4).
SHOCKS = tuple([mkl.Shock('keyrate', 1e-4, key=j, ccy='USD', label=f'kr{k:g}y.USD')
                for j, k in enumerate(mkl.KEY_TENORS)]
               + [mkl.Shock('keyrate', 1e-4, key=j, ccy='EUR', label=f'kr{k:g}y.EUR')
                  for j, k in enumerate(mkl.KEY_TENORS)]
               + [mkl.Shock('parallel', 1e-4, ccy='USD', label='par.USD'),
                  mkl.Shock('parallel', 1e-4, ccy='EUR', label='par.EUR'),
                  mkl.Shock('spread', 1e-4, bucket='A.CORP', label='spread:A.CORP'),
                  mkl.Shock('spread', 1e-4, bucket='BBB.CORP', label='spread:BBB.CORP'),
                  mkl.Shock('basis', 1e-4, label='basis'),
                  mkl.Shock('fx', 0.01, ccy='EUR', label='fx:EUR')])
COL = {'par_usd': 10, 'par_eur': 11, 'fx_eur': 15}
CAND = {'bonds': U.C_BOND, 'eurpkg': U.C_EURPKG, 'usd_swaps': U.C_USDSWAP,
        'eur_swaps': U.C_EURSWAP, 'fxfwd': U.C_FXFWD, 'fallback_bond': 2}
STRESS = mkl.Shock('composite', label='stress', parts=(
    mkl.Shock('parallel', -0.015, ccy='USD'), mkl.Shock('parallel', -0.010, ccy='EUR'),
    mkl.Shock('fx', 0.08, ccy='EUR'), mkl.Shock('spread', 0.005)))

STRATEGY = dict(
    opening_ratio=1.05,        # opening assets = 105% of the liability value at close -1
    cash0=0.0, min_cash=0.0, cash_floor_ratio=0.01,
    bond_cost=0.001, fx_cost=0.0003, swap_cost_bp_yr=0.2,
    reinvest=0.99, eur_alloc=0.05, budget_weight=3.0,
    hedge_ratio=1.0, fx_hedge_ratio=1.0,
    stress_bp=150.0, stress_bp_eur=100.0, buffer_mult=1.0, buffer_mode='net',
    buffer_include_overlay=True,
    sweep=True)

SCENARIO_PARAMS = dict(
    eur_params=dict(curve_shift=0.012, a=0.6, b=0.06, sigma=0.018, eta=0.009, rho=-0.6, seed=99),
    two_ccy=g2pp.TwoCcyParams(spread_vol=0.25),
    spread_view=derived.SpreadView('graded', long_term=(('A.CORP', 0.012), ('BBB.CORP', 0.021)),
                                   grade_months=120),
    grid_months=600, n_table=1801, memo_days=11700, stress_month=30)


def _valuation_collect_outputs():
    return {'sum': {'pv': liability_pv(), 'cf': {
        k: cashflow_at_offset(k) for k in projection_months(valuation_month)
    } if shock == -1 else {}}}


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
    }, 'sum': {'net_cf': {t: net_cf(t) for t in projection_months}}}


def _five_keys():
    return [24, 60, 120, 240, 360]


def _book_projection_end():
    months = 12 * (maturity_age - age_at_entry()) - duration_mth()
    return max(0, int(months.max()))


def _market_key(as_of_month, scen_id, shock=-1):
    return None


def _actual_point(idx, scen_id):
    return None


def _valuation_point(valuation_month, idx, scen_id, shock=-1):
    return {'refs': {'act': Actual.collect(scen_id).individual[idx]}}


def _packaged_input_path():
    return pathlib.Path(lifelib.__file__).parent / 'libraries' / 'economic' / input_file


def _item_key(scen_id):
    return None


def _portfolio_key(scen_id):
    return {'refs': {'ue': Assets[scen_id], 'liab': Liabilities[scen_id]}}


def _results_key(scen_id):
    return {'refs': {'pfo': Portfolio[scen_id], 'lia': Liabilities[scen_id]}}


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
    data.new_cells('shock_key_months', _five_keys)
    data.new_cells('book_projection_end', _book_projection_end)
    return data, formulas, refs


def _install(space, sec_formulas):
    for name, source in sec_formulas.items():
        if name not in space.cells:
            space.new_cells(name, source)
    space.new_cells('contract_net_cf', sec_formulas['net_cf'])


def _add(space, module, names):
    for n in names:
        space.new_cells(n, getattr(module, n))


def build_model(*, model_name='XINT', horizon=120, opening_book=None, opening_weights=None,
                templates=None, spot_days=None, input_dir=None, strategy=None, scen_params=None):
    """The integrated model.  ``horizon``: months of the run (T); the decision closes are
    the month ends 11, 23, ... < T - 1.  Books and templates are prepared outside the model
    (``universe``) and passed in as References."""
    import modelx as mx
    T = int(horizon)
    n_nodes = T + 2
    sp = dict(SCENARIO_PARAMS, **(scen_params or {}))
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
    closes = tuple(12 * d - 1 for d in range(0, (T - 1) // 12 + 1))

    scen = model.new_space('Scenarios')
    for k, v in dict(ESG=esg, np=np, g2pp=g2pp, schema=schema, derived=derived, mkl=mkl,
                     base_date=U.BASE, indices=U.INDICES, shock_list=SHOCKS, stress_id=STRESS_ID,
                     stress_shock=STRESS, n_nodes=n_nodes,
                     spot_days=U.spot_days(n_nodes) if spot_days is None else spot_days,
                     **sp).items():
        setattr(scen, k, v)
    _add(scen, cells_market, ('dom_factors', 'for_factors', 'g2_set', 'det_set', 'stress_set',
                              'set_info', 'path', 'fixings', 'shock_def', 'context_for', 'node_date'))
    market = model.new_space('Market', formula=_market_key)
    market.Scenarios = scen
    _add(market, cells_market, ('context', 'price', 'rate'))

    common = {**sec_refs, 'data': data, 'ESG': esg, 'Market': market, 'np': np}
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

    strategy_space = model.new_space('Strategy')
    for k, v in dict(STRATEGY, **(strategy or {})).items():
        setattr(strategy_space, k, v)

    liab = model.new_space('Liabilities', formula=_item_key)
    for k, v in dict(Actual=actual_space, Valuation=valuation_space, horizon=T, np=np,
                     n_keys=5).items():
        setattr(liab, k, v)
    _add(liab, cells_liabilities, ('actual_sums', 'payment', 'value', 'sensitivity',
                                   'sensitivities', 'expected_flows'))

    ob = opening_book if opening_book is not None else U.opening_book()
    asp = model.new_space('Assets', formula=_item_key)
    for k, v in dict(Market=market, Scenarios=scen, assetlib=assetlib, np=np, opening_book=ob,
                     opening_weights=(U.opening_weights() if opening_weights is None
                                      else np.asarray(opening_weights, float)),
                     templates=templates if templates is not None else U.template_books(T),
                     horizon=T).items():
        setattr(asp, k, v)
    _add(asp, cells_assets, ('ctx', 'opening', 'opening_R', 'opening_val', 'opening_risk',
                             'plan', 'candidate_eval'))
    asp.cells['candidate_eval'].is_cached = False

    pfs = model.new_space('Portfolio', formula=_portfolio_key)
    for k, v in dict(Assets=asp, Liabilities=liab, Market=market, Scenarios=scen,
                     Strategy=strategy_space, assetlib=assetlib, pf=portfoliolib, np=np,
                     nnls=scipy.optimize.nnls, horizon=T, C=len(U.CCYS), REP=U.USD, NS=U.NS,
                     CSAS=U.CSAS, COL=COL, CAND=CAND,
                     SWAP_TENORS=np.asarray(U.SWAP_TENORS, float), ue=None, liab=None).items():
        setattr(pfs, k, v)
    names = [n for n in dir(cells_portfolio) if callable(getattr(cells_portfolio, n))
             and getattr(cells_portfolio, n).__module__ == cells_portfolio.__name__]
    _add(pfs, cells_portfolio, names)

    res = model.new_space('Results', formula=_results_key)
    for k, v in dict(Portfolio=pfs, Liabilities=liab, pf=portfoliolib, CCYS=U.CCYS,
                     pfo=None, lia=None).items():
        setattr(res, k, v)
    _add(res, cells_results, ('month_row', 'decision_row', 'by_family'))
    return model
