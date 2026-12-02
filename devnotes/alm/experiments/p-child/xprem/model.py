"""TermPricing: Term_US_SEC's projection made into a pricing model with an unknown premium.

The projection formulas are Term_US_SEC.Projection's own, read from the library (never edited
there), with four replaced and a few added:

* ``premium_pp_ann_py(y)``: the guaranteed schedule is replaced by a priced one.
  - variant AFFINE: every year's premium is ``prem_rate() x`` a reference schedule (level rate
    and ART rates from the mortality basis, plus the policy fee).  The jump ratio does not move
    with the unknown, so every cash flow is affine in it.
  - variant NONAFFINE: the level premium is ``max(prem_rate() x face/1000 + fee, min_premium)``
    and the ART rates are fixed.  The unknown moves the jump ratio, hence the shock lapse
    (Term_US_SEC's jump-ratio buckets: a step function) and, on points without an M(1)
    override, the PLT mortality factor M(1) = min(1 + 0.55 (J - 1), 8); first-year commission
    is capped per policy; the minimum premium makes the residual flat at low rates.
* ``mort_rate(t)``: a sex factor (female 0.8) so that sex is a rating factor.
* ``commissions(t)``: the cap above (NONAFFINE only).
* added: ``prem_rate``, ``sex_factor``, ``art_rate_py``, ``ref_level_rate``, ``disc_v``,
  ``disc_factor``, ``pv_net_cf``, ``pv_premiums``, ``margin``, ``npv_at(r)``, ``irr_result``,
  ``irr``, ``sign_changes``, ``residual`` (the target, selected by ``target_kind``: MARGIN
  pv_net_cf - m pv_premiums; IRR irr - hurdle, an inner root per evaluation; NPV_HURDLE npv at
  the hurdle rate).

Spaces (where the unknown premium lives):

* ``Base``           all formulas; ``prem_rate() = prem_ref`` (a Reference)
* ``PricingR[idx]``  (ii) the unknown as a Reference assigned by a driver
* ``PricingS[idx, prem]``  (i) the unknown as a Space parameter; collect over idx, sum outputs
* ``PricingV[idx, rates]`` (i) a vector of unknowns (by point or by rating cell); collect over
  idx with individual outputs: the batched evaluation of lockstep roots (cases 1 and 2)
* ``PricingK[k, idx, prem]`` (i) one-element-domain collect: one projection per collect call
* ``Calib[idx]`` with child ``Trial[prem]``: the per-point solve as a Cell, trial projections
  as ItemSpaces of a child Space of the item; collect over idx
* ``CalibK[idx]``    the per-point solve through ``PricingK.collect(idx, p)``; collect over idx
* ``CalibC[idx]``    (iii) every projection Cell takes the unknown ``p`` as a Cells parameter
* ``Book``           case 3 (book scale) and the lockstep drivers for cases 1 and 2
"""
import ast
import math
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import premsolve  # noqa: E402

PRODUCT = Path('/home/user/lifelib/lifelib/libraries/uslib/products/term_life')
INPUTS = Path('/home/user/alm_build/x-prem/inputs')
POINTS_FILE = 'pricing_points.csv'

DROP = {'model_point', 'sex', 'rate_class', 'plan', 'premium_mode', 'result_cf',
        'result_cf_annual', 'result_pols', 'premium_schedule', 'phase', 'band'}

# ----------------------------------------------------------------------------------------
# Replaced and added projection formulas (sources; they run in modelx's namespace)

NEW_CELLS = {}


def cell(fn):
    import inspect, textwrap
    NEW_CELLS[fn.__name__] = textwrap.dedent(inspect.getsource(fn))
    return fn


@cell
def premium_pp_ann_py(y):
    """Annualised premium of policy year y: priced (see the module docstring)."""
    n = policy_term()
    fa = sum_assured() / 1000.0
    if variant == AFFINE:
        if y <= n:
            return prem_rate() * (ref_level_rate() * fa + policy_fee)
        return prem_rate() * (art_rate_py(y) * fa + policy_fee)
    if y <= n:
        return max(prem_rate() * fa + policy_fee, min_premium)
    return art_rate_py(y) * fa + policy_fee


@cell
def art_rate_py(y):
    """ART rate per 1000 of face in policy year y: art_load x the expected claim cost."""
    a = age_at_entry() + y - 1
    if a < data.mort_age_first() or a > data.mort_age_last():
        raise ValueError(f"point_id {point_id()}: no mortality at attained age {a}")
    return art_load * 1000.0 * float(data.mort_table_array()[a]) * class_factor() * sex_factor()


@cell
def ref_level_rate():
    """Reference level rate per 1000 (AFFINE): level_load x the claim cost at mid-term age."""
    a = age_at_entry() + policy_term() // 2
    return level_load * 1000.0 * float(data.mort_table_array()[a]) * class_factor() * sex_factor()


@cell
def sex_factor():
    """Mortality multiplier of the point's sex: female_mort_factor for F, 1 for M."""
    return female_mort_factor if data.is_female()[idx] else 1.0


@cell
def mort_rate(t):
    """Term_US_SEC's mort_rate with the sex factor."""
    d = policy_year(t) - policy_term()
    return min(mort_rate_base(t) * class_factor() * sex_factor()
               * (plt_mort_factor(d) if d >= 1 else 1.0), 1.0)


@cell
def commissions(t):
    """Commission; in NONAFFINE the first-year commission is capped per policy."""
    if variant == NONAFFINE and duration(t) == 0:
        if not prem_due(t):
            return 0.0
        cap = comm_cap * prem_cycle() / 12.0
        return min(comm_rate(t) * premium_pp(t), cap) * pols_if(t)
    return comm_rate(t) * premiums(t)


@cell
def disc_v():
    return (1.0 + disc_rate) ** (-1.0 / 12.0)


@cell
def disc_factor(t):
    return disc_v() ** t


@cell
def pv_net_cf():
    s = 0.0
    for t in range(proj_len()):
        s += net_cf(t) * disc_factor(t)
    return s


@cell
def pv_premiums():
    s = 0.0
    for t in range(proj_len()):
        s += premiums(t) * disc_factor(t)
    return s


@cell
def margin():
    return pv_net_cf() / pv_premiums()


@cell
def npv_at(r):
    """NPV of net_cf at the annual effective rate r, cash flows at t / 12 years."""
    v = (1.0 + r) ** (-1.0 / 12.0)
    s = 0.0
    d = 1.0
    for t in range(proj_len()):
        s += net_cf(t) * d
        d = d * v
    return s


@cell
def sign_changes():
    n = 0
    last = 0.0
    for t in range(proj_len()):
        c = net_cf(t)
        if c != 0.0:
            if last != 0.0 and (c > 0.0) != (last > 0.0):
                n += 1
            last = c
    return n


@cell
def irr_result():
    """The inner root: IRR of net_cf, as premsolve.RootResult.as_tuple()."""
    return solver.irr_bracketed(npv_at, irr_lo, irr_hi)


@cell
def irr():
    r = irr_result()
    return r[0] if r[2] in ('converged', 'below_range', 'above_range') else math.nan


@cell
def residual():
    """The calibration residual, by target_kind: zero at the target."""
    if target_kind == MARGIN:
        return pv_net_cf() - target_margin * pv_premiums()
    if target_kind == IRR:
        return irr() - hurdle_irr
    return npv_at(hurdle_irr)


BASE_REFS = dict(
    variant=1, AFFINE=0, NONAFFINE=1, target_kind=0, MARGIN=0, IRR=1, NPV_HURDLE=2,
    target_margin=0.05, hurdle_irr=0.10, disc_rate=0.08, art_load=3.0, level_load=1.5,
    policy_fee=65.0, min_premium=150.0, comm_cap=1500.0, female_mort_factor=0.8,
    irr_lo=-0.95, irr_hi=5.0, prem_ref=1.0, math=math, solver=premsolve)

CALIB_REFS = dict(root_xtol=1e-9, root_ftol=-1.0, root_maxiter=100, variant=1, NONAFFINE=1, affine_lo=0.2,
                  affine_hi=5.0)

# The per-point solve, in several call shapes (B).  A per-point bracket comes from the table.


def _solve_bound():
    """Bound Cell: the residual is this item's Cell trial_residual(p)."""
    return solver.root(trial_residual, bracket_lo(), bracket_hi(), xtol=root_xtol, ftol=root_ftol,
                       maxiter=root_maxiter).as_tuple()


SOLVE_LAMBDA = ("lambda: solver.root(lambda p: Trial[p].residual(), bracket_lo(), bracket_hi(), "
                "xtol=root_xtol, ftol=root_ftol, maxiter=root_maxiter).as_tuple()")


def _solve_object():
    """Callable object: premsolve.Output(space, name) evaluates space[x].name()."""
    return solver.root(solver.Output(Trial, 'residual'), bracket_lo(), bracket_hi(), xtol=root_xtol,
                       ftol=root_ftol, maxiter=root_maxiter).as_tuple()


def _solve_item():
    """Solver-owned evaluation: root_item evaluates Trial[x].residual() and deletes Trial[x]."""
    return solver.root_item(Trial, (), 'residual', bracket_lo(), bracket_hi(), xtol=root_xtol,
                            ftol=root_ftol, maxiter=root_maxiter).as_tuple()


def _solve_affine():
    """Affine shortcut: two evaluations, closed form, one check; Brent if the check fails."""
    r = solver.root_affine(trial_residual, bracket_lo(), bracket_hi(), rtol=1e-9)
    if r.status == 'converged':
        return r.as_tuple()
    s = solver.root(trial_residual, bracket_lo(), bracket_hi(), xtol=root_xtol, ftol=root_ftol,
                    maxiter=root_maxiter)
    return (s.x, s.fx, 'fallback-' + s.status, s.evaluations + 3, *s.bracket)


def _calib_outputs():
    return {'individual': {'premium': premium(), 'fx': solve()[1], 'status': solve()[2],
                           'evaluations': solve()[3]}}


def _release_residual(p):
    """P-CHILD: read the trial's residual, then release the trial item (del in the item)."""
    value = Trial[p].residual()
    del Trial[p]
    return value


def build_model(name='TermPricing', points_file=POINTS_FILE):
    import modelx as mx
    m = mx.new_model(name)
    src = mx.read_model(PRODUCT / 'Term_US_SEC', name=name + 'Source')
    try:
        data = src.Data.copy(m, 'Data')
        proj = src.Projection
        formulas = {n: c.formula.source for n, c in proj.cells.items() if n not in DROP}
        refs = {n: getattr(proj, n) for n in proj.refs
                if not n.startswith('_') and n not in ('data', 'idx', 'pd')}
    finally:
        src.close()
    m.path = INPUTS / name
    data.model_point_file = points_file
    data.new_cells('is_female', lambda: (model_point_table()['sex'] == 'F').to_numpy(dtype='int64'))

    def rating_cell():
        """(age band, sex, plan) cell of every point: int64 [point]."""
        t = model_point_table()
        band = np.minimum((t['age_at_entry'].to_numpy() - 35) // 10, 2)
        plan = t['plan'].map({'T10': 0, 'T20': 1, 'T30': 2}).to_numpy()
        return (band * 6 + (t['sex'] == 'F').to_numpy() * 3 + plan).astype('int64')
    data.new_cells('rating_cell', rating_cell)
    data.new_cells('n_rating_cells', lambda: 18)
    data.new_cells('bracket_lo', lambda: model_point_table()['prem_lo'].to_numpy(dtype='float64'))
    data.new_cells('bracket_hi', lambda: model_point_table()['prem_hi'].to_numpy(dtype='float64'))

    formulas.update(NEW_CELLS)
    base = m.new_space('Base')
    for n, s in formulas.items():
        base.new_cells(n, s)
    base.new_cells('prem_rate', 'lambda: prem_ref')
    for n, v in {**refs, **BASE_REFS}.items():
        setattr(base, n, v)
    base.data = data
    base.idx = 0

    pr = m.new_space('PricingR', bases=base, formula=lambda idx: None)

    ps = m.new_space('PricingS', bases=base, formula=lambda idx, prem: None)
    ps.prem_rate.formula = 'lambda: prem'
    ps.points = (0,)
    ps.set_collect(over={'idx': 'points'},
                   outputs=lambda: {'sum': {'pv_net_cf': pv_net_cf(), 'pv_premiums': pv_premiums()}})

    pv = m.new_space('PricingV', bases=base, formula=lambda idx, rates: None)
    pv.BY_POINT, pv.BY_CELL, pv.rate_key = 0, 1, 0
    pv.new_cells('rate_index', lambda: int(data.rating_cell()[idx]) if rate_key == BY_CELL else idx)
    pv.prem_rate.formula = 'lambda: float(rates[rate_index()])'
    pv.points = (0,)
    pv.set_collect(over={'idx': 'points'},
                   outputs=lambda: {'individual': {'pv_net_cf': pv_net_cf(),
                                                   'pv_premiums': pv_premiums(),
                                                   'residual': residual()}})

    pk = m.new_space('PricingK', bases=base, formula=lambda k, idx, prem: None)
    pk.prem_rate.formula = 'lambda: prem'
    pk.one = (0,)
    pk.set_collect(over={'k': 'one'}, outputs=lambda: {'sum': {'residual': residual()}})

    def add_calib_cells(space, trial_cell):
        space.new_cells('trial_residual', trial_cell)
        space.new_cells('bracket_lo', lambda: float(data.bracket_lo()[idx]) if variant == NONAFFINE else affine_lo)
        space.new_cells('bracket_hi', lambda: float(data.bracket_hi()[idx]) if variant == NONAFFINE else affine_hi)
        space.new_cells('solve', _solve_bound)
        space.new_cells('premium', lambda: solve()[0])
        space.new_cells('solve_affine', _solve_affine)
        for n, v in {**CALIB_REFS, 'solver': premsolve, 'data': data, 'math': math}.items():
            setattr(space, n, v)
        space.points = (0,)
        space.set_collect(over={'idx': 'points'}, outputs=_calib_outputs)

    calib = m.new_space('Calib', formula=lambda idx: None)
    trial = calib.new_space('Trial', bases=base, formula=lambda prem: None)
    trial.prem_rate.formula = 'lambda: prem'
    add_calib_cells(calib, lambda p: Trial[p].residual())
    calib.new_cells('solve_lambda', SOLVE_LAMBDA)
    calib.new_cells('solve_object', _solve_object)
    calib.new_cells('solve_item', _solve_item)

    # P-CHILD: the same solve with the trial a child Space that declares collect (one
    # coordinate), and with each trial item released by the formula after its residual.
    calibn = m.new_space('CalibN', formula=lambda idx: None)
    trialn = calibn.new_space('Trial', bases=base, formula=lambda prem, one: None)
    trialn.prem_rate.formula = 'lambda: prem'
    trialn.ones = (0,)
    trialn.set_collect(over={'one': 'ones'}, outputs=lambda: {'sum': {'residual': residual()}})
    add_calib_cells(calibn, lambda p: Trial.collect(p).sum.residual)

    calibr = m.new_space('CalibR', formula=lambda idx: None)
    trialr = calibr.new_space('Trial', bases=base, formula=lambda prem: None)
    trialr.prem_rate.formula = 'lambda: prem'
    add_calib_cells(calibr, _release_residual)

    calibk = m.new_space('CalibK', formula=lambda idx: None)
    calibk.PricingK = pk
    add_calib_cells(calibk, lambda p: PricingK.collect(idx, p).sum.residual)

    calibc = m.new_space('CalibC', formula=lambda idx: None)
    cnames = set(formulas) | {'prem_rate'}
    for n, s in formulas.items():
        calibc.new_cells(n, add_cells_param(s, cnames))
    calibc.new_cells('prem_rate', 'lambda p: p')
    # a bound Cell no longer fits the solver once every Cell takes p: close over p instead
    calibc.irr_result.formula = 'lambda p: solver.irr_bracketed(lambda r: npv_at(r, p), irr_lo, irr_hi)'
    for n, v in {**refs, **BASE_REFS}.items():
        setattr(calibc, n, v)
    add_calib_cells(calibc, lambda p: residual(p))

    book = m.new_space('Book')
    for n, v in {'PricingS': ps, 'PricingV': pv, 'solver': premsolve, 'data': data,
                 'target_margin': 0.05, 'scale_lo': 0.2, 'scale_hi': 5.0, 'root_xtol': 1e-9}.items():
        setattr(book, n, v)

    def book_residual(s):
        r = PricingS.collect(s).sum
        return r.pv_net_cf - target_margin * r.pv_premiums
    book.new_cells('book_residual', book_residual)
    book.new_cells('scale', lambda: solver.root(book_residual, scale_lo, scale_hi, xtol=root_xtol).as_tuple())
    book.new_cells('scale_affine', lambda: solver.root_affine(book_residual, scale_lo, scale_hi).as_tuple())
    return m


class _AddParam(ast.NodeTransformer):
    def __init__(self, names):
        self.names = names

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in self.names:
            node.args.append(ast.Name('p', ast.Load()))
        return node


def add_cells_param(source, names):
    """Rewrite a formula so that it takes the unknown ``p`` and passes it to every Cell (iii)."""
    tree = ast.parse(source)
    fn = tree.body[0]
    if isinstance(fn, ast.Expr):            # a lambda source
        lam = fn.value
        lam.args.args.append(ast.arg('p'))
        _AddParam(names).visit(lam)
        return ast.unparse(lam)
    fn.args.args.append(ast.arg('p'))
    fn.body = [_AddParam(names).visit(s) for s in fn.body]
    fn.decorator_list = []
    return ast.unparse(fn)


def set_refs(model, **refs):
    """Set References on every Space that has them (an export copies inherited References into
    each Space, so a derived Space does not follow its base there)."""
    spaces = [model.Base, model.PricingR, model.PricingS, model.PricingV, model.PricingK,
              model.Calib, model.Calib.Trial, model.CalibK, model.CalibC, model.Book]
    for sp in spaces:
        for k, v in refs.items():
            if hasattr(sp, k):
                setattr(sp, k, v)


# ----------------------------------------------------------------------------------------
# model points


def write_points(n=1000, seed=20261201, folder=INPUTS):
    """n new-business points issued at the valuation date, written beside the product CSVs."""
    folder.mkdir(parents=True, exist_ok=True)
    for f in PRODUCT.glob('*.csv'):
        shutil.copyfile(f, folder / f.name)
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        plan = ['T10', 'T20', 'T30'][rng.integers(3)]
        top = {'T10': 65, 'T20': 60, 'T30': 55}[plan]
        age = int(rng.integers(35, top + 1))
        rows.append(dict(
            point_id=i + 1, policy_id=f'PR-{i + 1:06d}', age_at_entry=age,
            sex=['M', 'F'][rng.integers(2)],
            rate_class=['PPlusNT', 'PNT', 'StdNT', 'StdTob'][rng.integers(4)],
            plan=plan,
            sum_assured=float(rng.choice([100000, 250000, 500000, 1000000, 2000000])),
            premium_mode=['A', 'SA', 'Q', 'M'][rng.integers(4)],
            policy_count=1.0,
            plt_mort_factor_override=(3.5 if i % 2 == 0 else np.nan),
            duration_mth=0, prem_lo=0.2, prem_hi=60.0))
    df = pd.DataFrame(rows)
    df.to_csv(folder / POINTS_FILE, index=False)
    return df
