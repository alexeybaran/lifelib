"""N3: N1's form K asset model linked one-way to the liability model, with ordinary modelx.

* ``load_sec(build, inputs)``  the compiled liability package (``dv01_sec_lite`` with the asset
  horizon in its collect, ``model_cy`` in ``build``) pointed at the book in ``inputs``.
* ``CapturedSource(path)``  the captured liabilities (Milestone I path data) in the shape of the
  liability model's ``Valuation`` collect: the same link path fed the captured arrays.
* ``build_kl(...)``  N1's form K model (``nalm.build_k``) without the captured liability
  References; a Space ``Liab`` (``nliab``) and the Cells of ``nform_kl``.
* ``attach_kl(...)``  the per-path References of an imported (exported or compiled) model.
"""
import importlib
import sys
from pathlib import Path

import numpy as np

import nalm

LIAB_REFS = ('pay', 'liab0')          # N1's captured liability inputs, replaced by the link
TABLES = ('model_point_table', 'mort_table', 'surr_charge_table', 'surr_charge_age_cap_table',
          'rate_scenario', 'withdrawal_table', 'mva_factor_table', 'shock_key_months')
KL_ARRAYS = tuple('lpay' if a == 'pay' else a for a in nalm.K_ARRAYS)


def asset_refs(refs):
    """N1's path References less the captured liability ones."""
    return {k: v for k, v in refs.items() if k not in LIAB_REFS}


def load_sec(build, inputs):
    """The compiled liability model of ``build`` reading the book in ``inputs`` (S0a layout).
    The build folder is appended to sys.path: it also holds an exported package ``model``,
    which must not shadow the Milestone I core's ``model``."""
    build = str(Path(build).resolve())
    if build not in sys.path:
        sys.path.append(build)
    module = importlib.import_module('model_cy')
    classes = importlib.import_module('model_cy._mx_classes')
    if Path(classes.__file__).suffix != '.so':
        raise RuntimeError(f'{build}: liability package imported without its extension')
    m = module.mx_model
    m.path = Path(inputs).resolve() / 'model'
    for t in TABLES:
        getattr(m.Data, t)()
    m.ESG.param_table()
    m.ESG.curve_knots()
    return m


class _Sums:
    def __init__(self, pv, cf):
        self.pv = pv
        self.cf = cf


class CapturedSource:
    """``collect(-1, scen_id, -1).sum`` with ``pv`` = the captured liability value at close -1
    and ``cf[k]`` = -(captured payment of month k): what ``Liab`` reads from the liability
    model, made of the captured arrays (``-(-x)`` is x, bit for bit)."""

    def __init__(self, path, T=600):
        self.sum = _Sums(float(path.liab_value(-1)), {t: -path.payment[t] for t in range(T)})

    def collect(self, month, scen_id, shock):
        if (month, shock) != (-1, -1):
            raise ValueError('captured liabilities: valuation date, base curve only')
        return self


def build_kl(refs, tb, amounts, src, name='NKL', export=False, scen_id=1, T=600):
    """Form K linked.  ``export``: ``tb`` and ``src`` are left None (set by ``attach_kl``)."""
    import nform_kl
    import nliab
    m = nalm.build_k(asset_refs(refs), tb, amounts, name=name, export=export)
    liab = m.new_space_from_module(nliab, name='Liab', refs={
        'src': None if export else src, 'scen_id': scen_id, 'T': T, 'np': np})
    run = m.Run
    del run.pay
    run.Liab = liab
    for f in (nform_kl.liab_pv, nform_kl.lpay, nform_kl.liab):
        run.new_cells(f.__name__, formula=f)
    run.cash_pre.formula = nform_kl.cash_pre
    run.target.formula = nform_kl.target
    return m


def spec_kl(T=600):
    s = nalm.spec_k()
    s['spaces']['Run']['cells'] = nalm.array_cells(KL_ARRAYS)
    s['spaces']['Liab'] = {'cells_param_size': {'t': T}}
    return s


def attach_kl(m, refs, tb, src, amounts=None):
    """Set the per-path References of an imported model before any item or Liab Cell is
    computed (a compiled model does not invalidate on a Reference change)."""
    nalm.attach(m, asset_refs(refs), tb, amounts)
    m.Liab.src = src


def run_months(space, T=600):
    return nalm.run_months(space, T)
