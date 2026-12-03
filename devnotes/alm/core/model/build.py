"""CORE-1: the modelx model of the asset / derivative / cash / portfolio core.

Levels (owner's modelling guidance: each calculation at the level whose lifetime matches it):

    static     Scenarios (sets, path registry, labels), Universe (books, templates, CSA table,
               haircuts), Strategy (default parameters), Runs (run specs), Compression and
               its calibration pair (CalibActual, CalibValuation on CalibMarket[s, v, shock])
    per path   Path[s] (what every run on path s shares: its scenario path and fixings, opening
               book unit economics, ...) and its children, released with it:
               Path[s].Market[v, shock] (contexts, read by assets and liabilities)
               Path[s].Liabilities (lifelib product model through collect: Actual, Valuation)
               Path[s].Supplier (a Cell-modelled asset handing rows to the portfolio)
    per run    Path[s].Run[r] (one projection; its inputs are ``run_spec()``)
    per step   Path[s].Run[r].Decision[dm] (pool, pool values and risk, inputs, plan;
               released after use)
    across     Path.collect(...) over path ids (declared outputs; workers when compiled)

The liability Spaces (Data, ESG, Actual, Valuation) are built as dv01_sec builds them; only
their two ``market`` Cells are changed, to read the path's ``Market[v, shock]``.  ``CalibActual`` /
``CalibValuation`` are the same Spaces over every policy: the full-precision reference of the
model-point compression option.
"""
import math
import pathlib
from pathlib import Path

import numpy as np
import scipy.cluster.vq

import lifelib
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import (
    actual, contract, valuation)

from almcore import assetlib, marketlib as mkl, portfoliolib, scenariolib
from almcore.mandate import Limit
from almcore.portfoliolib import decision as decmod, strategy as stratmod
from almcore.portfoliolib import (RunSpec, Scaled, StrategySpec, MergePolicy, NO_HAIRCUTS)
from almcore.scenariolib import derived, g2pp, schema

from . import (cells_decision, cells_liabilities, cells_market, cells_path, cells_run,
               cells_supplier, helpers, universe as U, views)

PRODUCT = Path(lifelib.__file__).parent / 'libraries' / 'uslib' / 'products' / 'fixed_deferred_annuity'
ECONOMIC = Path(lifelib.__file__).parent / 'libraries' / 'economic'
_DROPPED = ('scenario_rate', 'scenario_number', 'scenario_id')
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table')
STRESS_ID = 9001
N_RISK = len(U.shock_list())          # risk columns; named stresses follow
KR_USD = tuple(range(5))              # liability key-rate columns (reporting currency)
KR_COLS = tuple(range(10))            # (currency, key) columns of decisions

STRATEGY = dict(
    # funding and policy (portfolio)
    # operating cash: operating_cash x the total portfolio value, cash included; the base every
    # month ('current', default; second review N5) or held from the latest decision
    # ('decision': a selective-valuation run that must not value the book monthly)
    min_cash=0.0, operating_cash=0.02, operating_base='current',
    bond_cost=0.001, fx_cost=0.0003, swap_cost_bp_yr=0.2, xccy_cost_bp_yr=0.5,
    sale_mode='priority', sweep=True,
    # the buffer above the operating cash (owner, 2026-12-02): the asset / liability cash flows
    # of buffer_months offset by the worst instantaneous stressed change of the derivatives'
    # value ('cashflow'; a gain offsets the shortfall, buffer_cap_gains=True counts it as 0);
    # 'stress' / 'linear' the instantaneous call alone; 'none'
    buffer_method='cashflow', buffer_months=12, buffer_margin='stress', buffer_cap_gains=False,
    # third review F3 (owner, 2026-12-03): no clip by default -- the bid-offer of every
    # derivative trade in the objective deters their use; the clip (purchased units' stressed
    # gains not reducing the buffer) is a setting, buffer_purchase_gains=False
    buffer_purchase_gains=True,
    # fourth review M1 (pending the owner): a relaxed decision re-decided with the purchases'
    # gains clipped ('clip') or as it is ('count')
    relaxed_purchase_gains='count',
    buffer_mode='net', buffer_mult=1.0, stress_bp=150.0,
    buffer_at_open=True, buffer_use='cash',
    # between decisions: 'fund' (the funding rule only) or 'reinvest' (also invest liquidity
    # above the cash target monthly in the latest decision's SAA; owner, 2026-12-02)
    between='fund', reinvest_tol=0.01,
    # second review N2: several issuers per SAA bucket, clipped by the limits; investing
    # received cash is not turnover (reinvest_turnover=False, pending the owner); buckets the
    # pool does not offer: their weight spread over the offered ones ('renormalise') or cash
    reinvest_issuers=4, reinvest_turnover=False, reinvest_skipped='renormalise',
    reinvest_min_ticket=1000.0, reinvest_derivatives=False,
    # fourth round: what monthly reinvestment buys -- 'saa' (per SAA bucket the
    # representatives of up to reinvest_issuers issuers), 'decision' (the latest decision's
    # own purchases, repriced; the SAA pool when it bought none) or 'hybrid' (the decision's
    # purchases first, the SAA representatives for what their clips leave); spread and
    # clipped alike.  Owner (2026-12-03): 'hybrid' the default; 'decision' is not recommended
    # (a run total under it is not reproducible: INTERFACES)
    reinvest_source='hybrid',
    # fourth review M2: the reinvestment's target reserves the requirement of every month up
    # to the next decision, projected with the month's information ('next_decision'), or this
    # month's buffer only ('current', the earlier target), or the requirement at the next
    # decision date alone ('at_next_decision'; fifth review F5, a setting)
    reinvest_target='next_decision',
    saa_attrs=('ccy', 'family', 'tenor'), saa_edges=(36, 120),
    stresses=('stress_up', 'stress_down'),
    eligible=(), ladder_edges=(12,),
    # the mandate (rule and LP read the same parameters)
    kr_tol_rel=0.05, kr_tol_abs=50.0, ladder_buckets=1,
    ladder_buffer=0.10, turnover_max=float('inf'), fx_exposure_max=0.02, deriv_notional_max=1.0,
    # owner (2026-12-03): no turnover cap -- the bid-offer in the objective restrains
    # trading (bidoffer_mult scales it for sensitivity); turnover (min(sales, purchases)) is
    # reported; a cap remains possible as a setting (turnover_max, linear 'traded' form)
    bidoffer_mult=1.0,
    # bid-offer data (half-spreads): cash instruments on price by rating (a contract's own
    # 'half_spread' overrides; bond_cost where unrated), swaps swap_cost_bp_yr bp of the
    # fixed rate x DV01, FX forwards and conversions fx_cost x notional, cross-currency swaps
    # xccy_cost_bp_yr bp of basis x notional x remaining years (decision.deriv_cost)
    bond_half_spread=(('GOV', 0.0002), ('AAA', 0.0005), ('AA', 0.0010), ('A', 0.0015),
                      ('BBB', 0.0025), ('BB', 0.0050), ('B', 0.0075), ('NR', 0.0050)),
    sell_granularity='group', carry_weight=0.2, cash_drag=0.005,
    limits=(Limit('issuer', 'issuer', max_share=0.03, exempt=('UST', 'BUND')),
            Limit('rating', 'rating', per_key=(('BBB', 0.0, 0.25), ('A', 0.0, 0.50))),
            Limit('ccy', 'ccy', per_key=((0, 0.40, 1.0),))),
    rebalance=True, pricing=300)

SCENARIO_PARAMS = dict(
    eur_params=dict(curve_shift=0.012, a=0.6, b=0.06, sigma=0.018, eta=0.009, rho=-0.6, seed=99),
    two_ccy=g2pp.TwoCcyParams(spreads=U.SPREADS, spread_vol=0.25),
    spread_view=derived.SpreadView('auto', long_term=(('AA.CORP', 0.007), ('A.CORP', 0.012),
                                                      ('BBB.CORP', 0.021)), grade_months=120),
    grid_months=600, n_table=1801, memo_days=11700, stress_month=30,
    liab_disc_role='USD.OIS', liab_rate_role='USD.OIS')

def check_reinvest_supplier(specs, defaults, supplier, flow_candidates):
    """Second review N8: monthly reinvestment sizes its target on the buffer's window every
    month, which reads the supplied rows' expectations (E) at every month's node; a supplier
    that hands E only at the nodes of decisions every ``node_every`` > 1 months cannot serve
    it.  Raise at build, naming the runs, instead of late inside a projection."""
    every = int(supplier.get('node_every', 1))
    if every <= 1:
        return
    def holds(r, seen=()):
        """Run r holds supplied rows: its opening position names the supplier, or it opens
        from another run's state (``FromRun``: forward views too) that holds them, or it may
        buy them (``flow_candidates``) -- third review m5."""
        sp = specs.get(r)
        if sp is None or r in seen:
            return False
        op = sp.opening
        if op is not None and hasattr(op, 'books') and any(
                isinstance(b, str) and b == 'supplier' for _, b in op.books):
            return True
        if op is not None and hasattr(op, 'r') and hasattr(op, 's') and hasattr(op, 't'):
            return bool(flow_candidates) or holds(op.r, seen + (r,))
        return bool(flow_candidates) and sp.strategy.kind != 'none'

    bad = []
    for r, sp in specs.items():
        st = sp.strategy
        between = dict(st.params).get('between', defaults.get('between', 'fund'))
        if between != 'reinvest' or st.kind == 'none':
            continue
        if holds(r):
            bad.append(r)
    if bad:
        raise ValueError(
            f"runs {sorted(bad)}: between='reinvest' with supplied rows (held or offered) needs "
            f"the supplier's expectations at every month's node, but supplier node_every="
            f"{every}; build the supplier with node_every=1 or use between='fund'")


# node_every: the supplier hands E and K at the nodes of decisions every that many months
SUPPLIER = dict(term=180, loan_rate=0.055, cpr=0.08, cpr_beta=0.0, senior=0.8, coupons=(0.045, 0.07),
                node_every=1,
                disc='A.CORP.USD',
                risk_labels=tuple(f'kr{k}y.USD' for k in (2, 5, 10, 20, 30)) + ('par.USD',),
                offer_months=())


# ------------------------------------------------------------------ liability plumbing

def _valuation_collect_outputs():
    return {'sum': {'pv': liability_pv() * point_weight(), 'cf': {
        k: cashflow_at_offset(k) * point_weight() for k in projection_months(valuation_month)
    } if shock == -1 else {}}}


def _calib_valuation_outputs():
    return {'sum': {'pv': liability_pv()},
            'individual': {'cf': {k: cashflow_at_offset(k)
                                  for k in projection_months(valuation_month)}
                           if shock == -1 else {}}}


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
    }, 'sum': {'net_cf': {t: net_cf(t) * point_weight() for t in projection_months}}}


def _five_keys():
    return [24, 60, 120, 240, 360]


def _book_projection_end():
    months = 12 * (maturity_age - age_at_entry()) - duration_mth()
    return max(0, int(months.max()))


def _key_none(s, v, shock=-1):
    return None


def _actual_point(idx, scen_id):
    return None


def _valuation_point(valuation_month, idx, scen_id, shock=-1):
    return {'refs': {'act': ActualSrc.collect(scen_id).individual[idx]}}


def _packaged_input_path():
    return pathlib.Path(lifelib.__file__).parent / 'libraries' / 'economic' / input_file


def _path_key(s):
    return None


def _run_key(r):
    return None


def _decision_key(dm):
    return None


def _actual_market(t):
    return Market[scen_id, t, -1]


def _valuation_market():
    return Market[scen_id, valuation_month + 1, shock]


def _path_actual_point(idx):
    return None


def _path_valuation_point(valuation_month, idx, shock=-1):
    return {'refs': {'act': ActualSrc.collect().individual[idx]}}


def _path_actual_market(t):
    return Market[t, -1]


def _path_valuation_market():
    return Market[valuation_month + 1, shock]


def _key_vshock(v, shock=-1):
    return None


def _point_indices():
    return Compression.points()


def _full_indices():
    return Compression.full_indices()


def _point_weight():
    return Compression.weight(idx)


def _one():
    return 1.0


def _path_outputs():
    """Declared outputs of Path.collect (aggregation over paths): per path, for each run in
    ``agg_runs``, cash (reporting), shortfall and value at the months in ``agg_months``, the
    liability value at ``agg_closes``; summed: shortfall by month."""
    out = {}
    for r_ in agg_runs:
        R = Run[r_]
        f = {t: fxv(t) for t in agg_months}
        out[r_] = {'cash': {t: float(R.cash(t) @ f[t]) for t in agg_months},
                   'shortfall': {t: R.shortfall(t) for t in agg_months},
                   'value': {t: R.value(t) for t in agg_months},
                   'min_cash': min(float(R.cash(t) @ fxv(t)) for t in range(R.v0(), R.last() + 1))}
    return {'individual': {'runs': out, 'liab': {v: liab_value(v) for v in agg_closes}},
            'sum': {'shortfall': {t: sum(Run[r_].shortfall(t) for r_ in agg_runs)
                                  for t in agg_months}}}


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


def _add(space, module, names=None):
    if names is None:
        names = [n for n in dir(module) if callable(getattr(module, n))
                 and getattr(getattr(module, n), '__module__', None) == module.__name__
                 and not n.startswith('_')]
    for n in names:
        space.new_cells(n, getattr(module, n))


def _liability_pair(parent, prefix, common, closes, T, full, per_path=False):
    """The product model's Actual / Valuation Spaces under ``parent``: the model (the
    calibration pair, keyed by ``scen_id``) or a path's ``Liabilities`` (keyed without it:
    the path is the enclosing item, and the pair is released with it)."""
    fa, fv = (_path_actual_point, _path_valuation_point) if per_path else (_actual_point, _valuation_point)
    actual_space = parent.new_space_from_module(actual, name=prefix + 'Actual', formula=fa,
        refs={**common, 'projection_months': tuple(range(T)),
              'opening_months': tuple(c + 1 for c in closes)})
    valuation_space = parent.new_space_from_module(valuation, name=prefix + 'Valuation',
        formula=fv, refs={**common, 'ActualSrc': actual_space, 'act': None,
                          'collect_history': True})
    for space in (actual_space, valuation_space):
        space.new_cells_from_module(contract)
    valuation_space.new_cells('point_indices', actual_space.cells['point_indices'].formula.source)
    _install(actual_space, common['_sec'])
    _install(valuation_space, common['_sec'])
    actual_space.cells['market'].formula = _path_actual_market if per_path else _actual_market
    valuation_space.cells['market'].formula = _path_valuation_market if per_path else _valuation_market
    for space in (actual_space, valuation_space):
        space.cells['point_indices'].formula = _full_indices if full else _point_indices
        space.new_cells('point_weight', _one if full else _point_weight)
    valuation_space.set_collect(over={'idx': valuation_space.point_indices},
                                outputs=_calib_valuation_outputs if full else _valuation_collect_outputs)
    actual_space.set_collect(over={'idx': actual_space.point_indices}, outputs=_actual_collect_outputs)
    return actual_space, valuation_space


def default_specs(horizon):
    """Run 0: the outer projection (rule strategy, from node 0, opening book at 105% of the
    liability value); run 1: the same with the mandate optimiser.  Both value cash instruments
    selectively (decisions, sales, report months) and merge above 12 cohorts."""
    return {0: RunSpec(horizon=horizon, valuation='selective', label='outer, rule'),
            1: RunSpec(horizon=horizon, valuation='selective', strategy=StrategySpec('mandate'),
                       label='outer, mandate')}


def build_model(*, model_name='CORE1', horizon=120, opening_book=None, opening_weights=None,
                templates=None, spot_days=None, input_dir=None, strategy=None, scen_params=None,
                specs=None, supplier=None, flow_candidates=False, n_issuers=8,
                compression=0.0, agg_runs=(0,), agg_months=None, views_=None, n_g2=None,
                strategies=None,
                stress_shock=None, closes=None, liabilities='product', annuity=None):
    """The core model.  ``horizon``: months of the model (T); the runs' specs (``specs``,
    default: ``default_specs``) choose their own opening node and horizon <= T.  Books and
    templates are prepared outside the model (``universe``) and passed in as References."""
    import modelx as mx
    T = int(horizon)
    n_nodes = T + 1                   # nodes 0..T: the close of month T - 1 is node T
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
    closes = tuple(sorted(set(closes))) if closes is not None else \
        tuple(12 * d - 1 for d in range(0, (T - 1) // 12 + 1))
    if -1 not in closes:
        closes = (-1,) + closes
    shocks = U.shock_list() + U.stresses()
    n_g2_ = int(n_g2 if n_g2 is not None else 0)
    for vid in (views_ or {}):
        if vid == 0 or vid == STRESS_ID or vid >= views.FORWARD_BASE or 1 <= vid <= max(n_g2_, 1000):
            raise ValueError(f'view id {vid} collides with the model\'s own path ids (0, 1..n_g2 '
                             f'(G2++, ids up to 1000 reserved), {STRESS_ID}, forward views >= '
                             f'{views.FORWARD_BASE})')

    scen = model.new_space('Scenarios')
    for k, v in dict(ESG=esg, np=np, g2pp=g2pp, schema=schema, derived=derived, mkl=mkl,
                     base_date=U.BASE, indices=U.INDICES, shock_list=shocks, stress_id=STRESS_ID,
                     stress_shock=stress_shock or U.STRESS_PATH, n_nodes=n_nodes,
                     spot_days=U.spot_days(n_nodes) if spot_days is None else spot_days,
                     views=dict(views_ or {}), forward_base=views.FORWARD_BASE,
                     n_g2=int(n_g2 if n_g2 is not None else esg.scen_size()), **sp).items():
        setattr(scen, k, v)
    scen.Scenarios = scen
    _add(scen, cells_market, ('dom_factors', 'for_factors', 'g2_set', 'det_set', 'stress_set',
                              'set_info', 'source', 'shock_def', 'shock_index', 'liab_curve',
                              'liab_rate_curve')
         + (('path', 'fixings', 'context_for') if float(compression) > 1 else ()))
    # the calibration pair (a full-precision copy of the product model on its own market,
    # path 0 at t0) exists only when compression is on: it doubles the product model's
    # generated code, so a full-precision build (the default) leaves it out
    calibrate = float(compression) > 1
    if calibrate:
        calib_market = model.new_space('CalibMarket', formula=_key_none)
        calib_market.Scenarios = scen
        _add(calib_market, cells_market, ('price', 'rate'))
        calib_market.new_cells('context', cells_market.calib_context)
    else:
        calib_market = None

    comp = model.new_space('Compression')
    for k, v in dict(Data=data, np=np, kmeans2=scipy.cluster.vq.kmeans2, ratio=float(compression),
                     strata=True, seed=1, sample_points=()).items():
        setattr(comp, k, v)
    _add(comp, cells_liabilities, ('full_indices', 'calib_flows', 'selection', 'points',
                                   'weights', 'weight'))

    common = {**sec_refs, 'data': data, 'ESG': esg, 'Market': calib_market, 'np': np,
              'Compression': comp, '_sec': sec_formulas}
    common_refs = {k: v for k, v in common.items() if k != '_sec'}
    cal_v = None
    if calibrate:
        cal_a, cal_v = _liability_pair(model, 'Calib', {**common_refs, '_sec': sec_formulas},
                                       (-1,), T, full=True)
    comp.CalibValuation = cal_v

    # per path: Path[s] and its children (Market, Liabilities, Supplier); a collect over s
    # releases each path item with everything below it (review finding 3)
    path = model.new_space('Path', formula=_path_key)
    market = path.new_space('Market', formula=_key_vshock)
    for k, v in dict(Scenarios=scen, mkl=mkl, n_table=sp['n_table'], P=path).items():
        setattr(market, k, v)
    _add(market, cells_market, ('context', 'price', 'rate'))

    liab = path.new_space('Liabilities')
    for k, v in dict(CalibValuation=cal_v, Compression=comp, horizon=T, np=np, kr_cols=KR_USD,
                     closes=closes, Market=market, Scenarios=scen).items():
        setattr(liab, k, v)
    if liabilities == 'product':
        _liability_pair(liab, '', {**common_refs, 'Market': market, '_sec': sec_formulas},
                        closes, T, full=False, per_path=True)
    if liabilities == 'product':
        _add(liab, cells_liabilities, ('actual_sums', 'payment', 'value', 'sensitivity',
                                       'sensitivities', 'expected_flows', 'compression_error'))
    elif liabilities == 'annuity':
        liab.annuity = dict(dict(amount=9000.0, decay=0.002, term=T + 1), **(annuity or {}))
        _add(liab, cells_liabilities, ('ann_payment', 'sensitivity', 'sensitivities'))
        liab.new_cells('payment', cells_liabilities.ann_payment)
        liab.new_cells('value', cells_liabilities.ann_value)
        liab.new_cells('expected_flows', cells_liabilities.ann_expected_flows)
    else:
        raise ValueError(f'unknown liabilities option {liabilities!r}')

    uni = model.new_space('Universe')
    ob = opening_book if opening_book is not None else U.opening_book()
    for k, v in dict(opening_book=ob,
                     opening_weights=(U.opening_weights() if opening_weights is None
                                      else np.asarray(opening_weights, float)),
                     templates=templates if templates is not None else U.template_books(T, n_issuers=n_issuers),
                     csas=U.CSAS, par_rates=U.par_rates,
                     codes=decmod.Codes(issuers=U.FIXED_ISSUERS),
                     flow_candidates=bool(flow_candidates), conv=U.conventions()).items():
        setattr(uni, k, v)
    uni.new_cells('template', _template)

    strat = model.new_space('Strategy')
    strat.defaults = dict(STRATEGY, **(strategy or {}))
    # strategy kinds: the core's plus a framework's own (no module global is changed); the
    # runs make their strategy through this object (Reference ``pfs`` of Run and Decision)
    strat.registry = stratmod.Registry(strategies)

    sup = path.new_space('Supplier')
    for k, v in dict(Market=market, Scenarios=scen, assetlib=assetlib, np=np, horizon=T,
                     n_nodes=n_nodes, conv=U.conventions(),
                     supplier=dict(SUPPLIER, **(supplier or {})),
                     risk_nodes=tuple(c + 1 for c in U.decision_months(
                         T, dict(SUPPLIER, **(supplier or {})).get('node_every', 1)))).items():
        setattr(sup, k, v)
    _add(sup, cells_supplier)

    runs = model.new_space('Runs')
    runs.specs = dict(specs or default_specs(T))
    check_reinvest_supplier(runs.specs, strat.defaults, dict(SUPPLIER, **(supplier or {})),
                            flow_candidates)
    runs.new_cells('state', _runs_state)

    base = dict(Scenarios=scen, Universe=uni, Strategy=strat,
                Runs=runs, assetlib=assetlib, pf=portfoliolib, pfs=strat.registry,
                dec=decmod, mh=helpers, np=np, horizon=T, n_nodes=n_nodes, C=len(U.CCYS),
                REP=0, NS=U.CSAS.n, J=5, n_risk=N_RISK, kr_cols=KR_COLS, closes=closes)
    for k, v in base.items():
        setattr(path, k, v)
    for k, v in dict(mkl=mkl, derived=derived, views=dict(views_ or {}),
                     forward_base=views.FORWARD_BASE, spread_view=sp['spread_view'],
                     base_date=U.BASE).items():
        setattr(path, k, v)
    _add(path, cells_path)
    run = path.new_space('Run', formula=_run_key)
    for k, v in base.items():
        setattr(run, k, v)
    run.P = path                      # relative: in Path[s].Run[r] it is Path[s]
    _add(run, cells_run)
    dsp = run.new_space('Decision', formula=_decision_key)
    for k, v in base.items():
        setattr(dsp, k, v)
    dsp.P = path
    dsp.R = run                       # relative: Run[r] of the enclosing path item
    _add(dsp, cells_decision)
    runs.Path = path

    path.agg_runs = tuple(agg_runs)
    path.agg_months = tuple(agg_months if agg_months is not None else range(T))
    path.agg_closes = closes
    path.path_ids = (0,)
    path.set_collect(over={'s': 'path_ids'}, outputs=_path_outputs)
    return model


def _template(t):
    try:
        return templates[t]
    except KeyError:
        raise KeyError(f'no candidate template prepared for the close of month {t} '
                       '(prepare it with universe.template_books)') from None


def _runs_state(s, r, t):
    """The state of run r on path s after month t (read by a run that opens from it)."""
    return Path[s].Run[r].position(t)


def derive_run(model, name, formula, run_spec, refs=None, trial_id=None):
    """A framework's run Space: a child of ``Path`` derived from ``Run`` whose input Cell
    ``run_spec`` is replaced (e.g. a funding trial ``Trial[b]`` opening at value b).  The
    relative References to the enclosing items are set on the derived Space and its
    ``Decision`` child.  ``trial_id`` replaces the Cell of that name (the ``trial`` the
    strategy's selection policy sees); by default it returns the derived Space's item key
    (``b``), as ``Run.trial_id`` returns ``r``."""
    import inspect
    path = model.Path
    sp = path.new_space(name, bases=path.Run, formula=formula)
    for k, v in (refs or {}).items():
        setattr(sp, k, v)
    sp.P = path
    sp.cells['run_spec'].formula = run_spec
    if trial_id is None:
        key = tuple(inspect.signature(formula).parameters)
        trial_id = f'lambda: {key[0] if len(key) == 1 else "(" + ", ".join(key) + ")"}'
    sp.cells['trial_id'].formula = trial_id
    dsp = sp.spaces['Decision'] if 'Decision' in sp.spaces else \
        sp.new_space('Decision', bases=path.Run.Decision, formula=_decision_key)
    dsp.P = path
    dsp.R = sp
    return sp
