"""W14 liability build: N3's lite model (``dv01_sec_lite``, asset horizon 600 in its collect) with
capital stresses as its shock axis, made with ordinary modelx operations on the built model
(the shipped ``dv01_sec`` and ``dv01_sec_lite`` files are not changed).

usage: build_liab14.py FOLDER [build_cfg.py options] [-- compiler args]
       build_liab14.py --live            (the live model: base and every stress, printed)

The shock index of ``Valuation[-1, idx, scen_id, shock]`` and ``Market[as_of, scen_id, shock]``
names a stress (``STRESSES``; -1 is the base, as in DV01):

* ``Market.shock_weight`` is 1.0 for every shock (a parallel bump on every tenor) and the bump
  of shock s is ``shock_bps[s]`` (a Reference tuple) in place of the scalar ``shock_bp``: DV01's
  bump, ``(P**(-12/tenor) + bump)**(-tenor/12)``, is an annually compounded parallel shift of the
  valuation-date curve and of every forward rate the policies read (competitor rate, renewal
  quote, MVA yield);
* ``Valuation.lapse_rate_mth`` multiplies the annual surrender rate by ``lapse_mults[s]``
  (capped at 1.0; the base formula's arithmetic is unchanged when the multiplier is 1.0);
* ``Valuation``'s collect outputs the cash flows ``cf`` under every shock (the lite model kept
  them for the base curve only).

The shock count is the key-month count of the book's ``shock_steps.csv`` (``--shocks``); the key
months themselves are no longer read (every bump is parallel).

UNVERIFIED against the Bermuda rules (ARCHITECTURE.md 4.7: every rule statement unverified until
R1): the sizes below are illustrative capital stresses, not the BSCR's.
"""
import functools
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 's0a'))

# stress index: (name, parallel bump in annual compounding, lapse multiplier)
STRESSES = (('ir_up', 0.01, 1.0), ('ir_down', -0.01, 1.0), ('lapse_up', 0.0, 1.5))
SHOCKS_ARG = '12,24,36'          # three key months -> shock indices 0, 1, 2
H = int(os.environ.get('N3_HORIZON', '600'))

AFFECTED = '''def affected(maturity_month):
    """Whether the price changes under this stress (W14: a parallel bump of shock_bps[shock])."""
    return (shock >= 0 and shock_bps[shock] != 0.0 and maturity_month > as_of_month
            and shock_weight(maturity_month - as_of_month) != 0.0)
'''
SHOCK_WEIGHT = '''def shock_weight(tenor_month):
    """W14: every stress is a parallel bump (weight 1.0 on every tenor)."""
    if shock == -1:
        return 0.0
    return 1.0
'''
PRICE = '''def price(maturity_month):
    """Bond price from the cut to an absolute maturity, with the stress's parallel bump
    (annually compounded: (P**(-12/tenor) + bump)**(-tenor/12))."""
    base = base_price(maturity_month)
    tenor = maturity_month - as_of_month
    if tenor == 0 or shock == -1:
        return base
    bump = shock_bps[shock] * shock_weight(tenor)
    if bump == 0.0:
        return base
    annual_factor = base ** (-12.0 / tenor)
    return (annual_factor + bump) ** (-tenor / 12.0)
'''
LAPSE_MTH = '''def lapse_rate_mth(t):
    """w(t): the monthly total surrender rate, ``1 - (1 - w_annual)^(1/12)``; W14: the annual
    rate times the stress's lapse multiplier (capped at 1.0) when it is not 1.0."""
    if shock >= 0 and lapse_mults[shock] != 1.0:
        x = lapse_rate(t) * lapse_mults[shock]
        if x > 1.0:
            x = 1.0
        return 1.0 - (1.0 - x) ** (1.0 / 12.0)
    return 1.0 - (1.0 - lapse_rate(t)) ** (1.0 / 12.0)
'''


def _collect_all_shocks():
    """Sum liability PV and the cash flows of the months 0 .. cf_horizon - 1, every shock."""
    return {'sum': {'pv': liability_pv(), 'cf': {
        k: cashflow_at_offset(k) for k in range(cf_horizon)}}}


def stressed(model):
    """Apply the W14 stresses to a built lite model (ordinary modelx operations)."""
    import inspect
    mk = model.Market
    mk.shock_bps = tuple(float(s[1]) for s in STRESSES)
    mk.cells['affected'].formula = AFFECTED
    mk.cells['shock_weight'].formula = SHOCK_WEIGHT
    mk.cells['price'].formula = PRICE
    va = model.Valuation
    va.lapse_mults = tuple(float(s[2]) for s in STRESSES)
    va.cells['lapse_rate_mth'].formula = LAPSE_MTH
    va.set_collect(over={'idx': va.point_indices}, outputs=_collect_all_shocks)
    return model


def install():
    """``lite.build_model`` builds the W14 variant (horizon H, the stresses)."""
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec_lite import (
        model as lite)
    base = lite.build_model

    def build_model(**kw):
        kw.setdefault('cf_horizon', H)
        return stressed(base(**kw))
    lite.build_model = build_model
    return lite


def main_build():
    import build_cfg
    install()
    _small = build_cfg.small_spec

    def small_spec(model, spec):
        out = _small(model, spec)
        sizes = out['spaces']['Valuation']['cells_param_size']
        lo, hi = sizes['k']
        sizes['k'] = (lo, max(hi, H + 1))
        return out
    build_cfg.small_spec = small_spec
    return build_cfg.main()


def live(folder):
    """Build the live variant on the inputs in ``folder`` and print each stress's PV and the
    first cash flows (a check that the base is the lite model's and the stresses move)."""
    import json
    import time
    import build_cfg
    lite = install()
    folder = Path(folder)
    if not folder.exists():
        folder.mkdir(parents=True)
        build_cfg.prepare_book(folder, 'shipped', SHOCKS_ARG)
    m = lite.build_model(input_dir=folder)
    out = {}
    for s in (-1, 0, 1, 2):
        a = time.perf_counter()
        r = m.Valuation.collect(-1, 1, s).sum
        out[s] = dict(pv=float(r.pv), cf=[float(r.cf[k]) for k in range(H)],
                      seconds=time.perf_counter() - a)
        print(s, out[s]['pv'], out[s]['cf'][:3], sum(out[s]['cf']), round(out[s]['seconds'], 2))
    m.close()
    return out


if __name__ == '__main__':
    if sys.argv[1:2] == ['--live']:
        import json
        res = live(sys.argv[2] if len(sys.argv) > 2 else '/root/alm_build/m2/w14/liab_inputs')
        Path(sys.argv[3] if len(sys.argv) > 3 else HERE / 'results' / 'liab_live.json').write_text(
            json.dumps(res))
    else:
        sys.exit(main_build())
