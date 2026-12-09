"""The DV01 SEC model cut down to what an asset model reads from it, for asset prototyping.

The asset side reads, at the valuation date (the close before year 0, ``valuation_month`` -1)
on one ESG path: the book's liability PV on the base curve and on a shocked curve, and the
book's monthly liability cash flows on the base curve (``Valuation``'s collect sums ``pv`` and
``cf``).

:func:`build_model` builds the DV01 model of ``dv01_sec`` (unchanged) and then, with ordinary
modelx operations only (deleting Spaces, Cells and References, setting formulas), removes what
those results do not need:

* the ``Outer`` Space (the DV01/CS01 report);
* with ``keep_actual=False`` (the default) also the ``Actual`` Space.  ``Valuation`` then reads
  a policy's opening state from the model point table, as MYGA_US_SEC's ``Projection`` does:
  its eleven ``*_init`` Cells get MYGA_US_SEC's formulas back, its ``act``, ``Actual`` and
  ``collect_history`` References are deleted, and its ItemSpace formula admits
  ``valuation_month`` -1 alone.  At the valuation date, Actual's openings are the model point's
  own opening state; whether the results stay equal is checked, not assumed (S0a RECORD);
* every Cell of the remaining Spaces that no kept formula can reach.

With ``cf_horizon`` (an asset model's horizon in months, e.g. 600), ``Valuation``'s collect is
declared again (``set_collect``) with the base-curve cash flows ``cf`` over the months
``0 .. cf_horizon - 1`` after the close, in place of the months of the book's projection:
``cashflow_at_offset`` is 0 past a policy's end, so the months after the book's end read 0, and a
book longer than the horizon has its later months left out of ``cf`` (``pv`` covers them all).
The Reference ``cf_horizon`` of ``Valuation`` holds the horizon.  Reachability is by name:
  from the roots below, a Cell is kept if its name occurs (as a name or an attribute) in the
  formula of a kept Cell, the ItemSpace formulas or the collect output formulas, in whichever
  Space it is.  This over-keeps (a name shared by two Spaces keeps both) but never drops a Cell
  that a kept formula names.

The shipped ``dv01_sec`` package is not changed.
"""
import ast
import inspect
from pathlib import Path

import numpy as np

from ..dv01_sec import model as dv01

ROOTS = {
    'Valuation': ('liability_pv', 'cashflow_at_offset', 'projection_months', 'point_indices',
                  'collect_outputs'),
    'Actual': ('pols_if_open', 'av_pp_open', 'mgsv_pp_open', 'prem_accum_gmir_pp_open',
               'interest_credited_pp_open', 'interest_credited_pp_prev_anniv_open',
               'free_wd_allow_open', 'free_wd_remain_open', 'tax_basis_pp_open',
               'credit_rate_open', 'mva_ref_yield_locked_open', 'point_indices',
               'collect_outputs'),
    'Data': (*dv01.TABLES, 'shock_key_months', 'book_projection_end'),
    'ESG': ('param_table', 'curve_knots'),
}

# Valuation's opening state: read from Actual in dv01_sec, from the model point in MYGA_US_SEC.
INITS = ('pols_if_init', 'av_pp_init', 'mgsv_pp_init', 'prem_accum_gmir_pp_init',
         'interest_credited_pp_init', 'interest_credited_pp_prev_anniv_init',
         'free_wd_allow_init', 'free_wd_remain_init', 'tax_basis_pp_init', 'credit_rate_init',
         'mva_ref_yield_locked_init')


def _valuation_point_at_issue(valuation_month, idx, scen_id, shock=-1):
    if (isinstance(valuation_month, bool) or not isinstance(valuation_month, (int, np.integer))
            or valuation_month != -1):
        raise ValueError('this model values at the valuation date alone: valuation_month -1')
    if (isinstance(scen_id, bool) or not isinstance(scen_id, (int, np.integer))
            or not 1 <= scen_id <= ESG.scen_size()):
        raise ValueError('scen_id must identify a generated ESG path')
    return None


def _valuation_collect_outputs_horizon():
    """Sum liability PV and the base-curve cash flows of the months 0 .. cf_horizon - 1."""
    return {'sum': {'pv': liability_pv(), 'cf': {
        k: cashflow_at_offset(k) for k in range(cf_horizon)
    } if shock == -1 else {}}}


def _names(source):
    """Every name and attribute name in a formula's source."""
    found = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
    return found


def reachable(model, roots, extra_sources=()):
    """``{space: set of Cell names}`` reachable by name from ``roots`` and ``extra_sources``."""
    spaces = {name: model.spaces[name] for name in roots}
    by_name = {}
    for sname, space in spaces.items():
        for cname in space.cells:
            by_name.setdefault(cname, []).append(sname)
    kept = {s: set() for s in spaces}
    todo = [(s, c) for s, cells in roots.items() for c in cells]
    for source in extra_sources:
        todo += [(s, n) for n in _names(source) for s in by_name.get(n, ())]
    while todo:
        sname, cname = todo.pop()
        if cname in kept[sname]:
            continue
        kept[sname].add(cname)
        for n in _names(spaces[sname].cells[cname].formula.source):
            todo += [(s, n) for s in by_name.get(n, ())]
    return kept


def _sec_init_formulas():
    import modelx as mx
    source = mx.read_model(Path(dv01.__file__).resolve().parents[1] / 'MYGA_US_SEC',
                           name='MYGASECInitSource')
    try:
        return {name: source.Projection.cells[name].formula.source for name in INITS}
    finally:
        source.close()


def build_model(*, model_name='MYGASECDV01Lite', input_dir=None, keep_actual=False,
                cf_horizon=None):
    """The cut-down model; see the module docstring."""
    inits = None if keep_actual else _sec_init_formulas()
    model = dv01.build_model(model_name=model_name, input_dir=input_dir)
    try:
        del model.Outer
        sources = [inspect.getsource(f) for f in (dv01._valuation_collect_outputs,
                                                  dv01._market_key)]
        roots = {k: v for k, v in ROOTS.items() if keep_actual or k != 'Actual'}
        roots['Market'] = ()
        valuation = model.Valuation
        if keep_actual:
            sources += [inspect.getsource(f) for f in (
                dv01._actual_collect_outputs, dv01._actual_point, dv01._valuation_point)]
        else:
            for name in ('act', 'Actual', 'collect_history'):
                delattr(valuation, name)
            del model.Actual
            valuation.formula = _valuation_point_at_issue
            for name, source in inits.items():
                valuation.cells[name].formula = source
            sources.append(inspect.getsource(_valuation_point_at_issue))
        if cf_horizon is not None:
            valuation.cf_horizon = int(cf_horizon)
            valuation.set_collect(over={'idx': valuation.point_indices},
                                  outputs=_valuation_collect_outputs_horizon)
            sources.append(inspect.getsource(_valuation_collect_outputs_horizon))
        kept = reachable(model, roots, extra_sources=sources)
        for sname, names in kept.items():
            space = model.spaces[sname]
            for cname in [c for c in space.cells if c not in names]:
                delattr(space, cname)
    except BaseException:
        model.close()
        raise
    return model


def cell_counts(model):
    return {name: len(space.cells) for name, space in model.spaces.items()}
