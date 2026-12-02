"""X-LEVELS: the X-SBA funding solve with every calculation allocated to a Space level, on
UNMODIFIED modelx.  ``build_model(params, layouts)`` builds any subset of the layouts:

* ``Data``  (always)  static root Space: book, base curve, t0 unit values, sale order
            (contract level, path-independent; computed once, shared by every path).

* L2  ``Path[k, strat, method]`` collected over k (``Path.collect(strat, method)``): unit
      economics, liabilities, deflator, bracket (everything path-dependent that trials share)
      and ``solve()`` which runs the solver over the items of its own child Space
      ``Path[k, ...].Trial[b]`` (the monthly recursion; trial-specific).  ``Trial`` reads the path
      through a relative Reference ``pspace`` (-> the enclosing ``Path`` item); ``strat`` is the
      parent's parameter, visible in the child.  No driver deletes.

* L1  sibling Spaces (X-SBA's E1/E1b): durable ``PathD[k]`` with the same path Cells and a Cell
      ``solve(strat, method)`` that calls ``TrialD.collect(k, b, strat)``; ``TrialD[k, b, strat,
      dummy]`` is collected over the one-element domain and reads ``PathD[k]`` by key.

* L3  ``PathC[k, strat, method]`` collected over k, the recursion as Cells of the path item
      itself with funding ``b`` as a Cells argument (``cash(b, u)``; cells/trialc_cells.py).

* L4  nested collect, sibling form: ``PathN[k, strat, method]`` collected over k whose ``solve()``
      calls ``TrialD.collect(k, b, strat)`` (L1's TrialD, which reads the durable ``PathD[k]``).
      The child form (``Trial.collect`` inside a Path item) and passing the private item are
      probed in probe_nest4.py (they raise).

* V3  three levels: ``Val[v, strat, method]`` collected over valuation dates v; child
      ``Val.Path[k]`` iterated over k by a formula (no collect inside items); its child
      ``Trial[b]``.  Date v scales the liabilities by (1 + v * date_step); v = 0 is L2's problem.

Solver methods: 0 bisection on min_liq >= 0, 1 Brent on min_liq, 2 Brent on min_dliq, 3 forced
sweep of ``len(sweep_fracs)`` trials at b = f * PV(liabilities) (memory runs).
"""
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'cells'))
sys.path.insert(0, str(HERE))

import sbadata                  # noqa: E402
import sbakernels as kern       # noqa: E402
import solverlib                # noqa: E402
import xlmon                    # noqa: E402
import data_cells, path_cells, trial_cells, trialc_cells   # noqa: E402

TRIAL_CELLS_EXCLUDE = ('one',)


# ----------------------------------------------------------------------------- L2 / V3 formulas

def _l2_solve():
    if method == 0:
        r = solverlib.least_feasible(
            xlmon.wrap(lambda bb: Trial[bb].min_liq() >= 0.0, Trial), 0.0, hi(), rtol=solve_rtol)
    elif method == 1:
        r = solverlib.root(xlmon.wrap(lambda bb: Trial[bb].min_liq(), Trial), 0.0, hi(), rtol=solve_rtol)
    elif method == 2:
        r = solverlib.root(xlmon.wrap(lambda bb: Trial[bb].min_dliq(), Trial), 0.0, hi(), rtol=solve_rtol)
    else:
        f = xlmon.wrap(lambda bb: Trial[bb].min_liq(), Trial)
        total = 0.0
        for fr in sweep_fracs:
            total += f(fr * pv_liab())
        return (total, 0.0, len(sweep_fracs))
    return (r.x, r.lo, r.nfev)


def _l3_solve():
    if method == 0:
        r = solverlib.least_feasible(
            xlmon.wrap(lambda bb: min_liq(bb) >= 0.0), 0.0, hi(), rtol=solve_rtol)
    elif method == 1:
        r = solverlib.root(xlmon.wrap(lambda bb: min_liq(bb)), 0.0, hi(), rtol=solve_rtol)
    elif method == 2:
        r = solverlib.root(xlmon.wrap(lambda bb: min_dliq(bb)), 0.0, hi(), rtol=solve_rtol)
    else:
        f = xlmon.wrap(lambda bb: min_liq(bb))
        total = 0.0
        for fr in sweep_fracs:
            total += f(fr * pv_liab())
        return (total, 0.0, len(sweep_fracs))
    return (r.x, r.lo, r.nfev)


def _l4_solve():
    if method == 0:
        r = solverlib.least_feasible(
            xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_liq >= 0.0), 0.0, hi(),
            rtol=solve_rtol)
    elif method == 1:
        r = solverlib.root(xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_liq),
                           0.0, hi(), rtol=solve_rtol)
    elif method == 2:
        r = solverlib.root(xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_dliq),
                           0.0, hi(), rtol=solve_rtol)
    else:
        f = xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_liq)
        total = 0.0
        for fr in sweep_fracs:
            total += f(fr * pv_liab())
        return (total, 0.0, len(sweep_fracs))
    return (r.x, r.lo, r.nfev)


def _l5_solve():
    """P-CHILD: Trial is a child Space of the path item and declares collect (one coordinate)."""
    if method == 0:
        r = solverlib.least_feasible(
            xlmon.wrap(lambda bb: Trial.collect(bb).sum.min_liq >= 0.0), 0.0, hi(), rtol=solve_rtol)
    elif method == 1:
        r = solverlib.root(xlmon.wrap(lambda bb: Trial.collect(bb).sum.min_liq), 0.0, hi(),
                           rtol=solve_rtol)
    elif method == 2:
        r = solverlib.root(xlmon.wrap(lambda bb: Trial.collect(bb).sum.min_dliq), 0.0, hi(),
                           rtol=solve_rtol)
    else:
        f = xlmon.wrap(lambda bb: Trial.collect(bb).sum.min_liq)
        total = 0.0
        for fr in sweep_fracs:
            total += f(fr * pv_liab())
        return (total, 0.0, len(sweep_fracs))
    return (r.x, r.lo, r.nfev)


def _v5_reqs():
    return tuple(r.x for r in Path.collect().individual.values())


def _l1_solve(strat, method):
    """E1b: the solve as a Cell of the durable PathD[k]; each trial one TrialD.collect."""
    if method == 0:
        r = solverlib.least_feasible(
            xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_liq >= 0.0), 0.0, hi(),
            rtol=solve_rtol)
    elif method == 1:
        r = solverlib.root(xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_liq),
                           0.0, hi(), rtol=solve_rtol)
    elif method == 2:
        r = solverlib.root(xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_dliq),
                           0.0, hi(), rtol=solve_rtol)
    else:
        f = xlmon.wrap(lambda bb: TrialD.collect(k, bb, strat).sum.min_liq)
        total = 0.0
        for fr in sweep_fracs:
            total += f(fr * pv_liab())
        return (total, 0.0, len(sweep_fracs))
    return (r.x, r.lo, r.nfev)


def _path_outputs():
    return {'individual': {'x': solve()[0], 'lo': solve()[1], 'nfev': solve()[2]}}


def _trial_outputs():
    return {'sum': {'min_liq': min_liq(), 'min_dliq': min_dliq(), 'min_cash': min_cash(),
                    'borrow_months': borrow_months(), 'end_value': end_value()}}


def _val_reqs():
    return tuple(xlmon.after(Path[kk].solve()[0], Path, kk) for kk in path_ids)


def _val_outputs():
    return {'individual': {'worst': max(reqs()), 'reqs': reqs()}}


def _val_path_liab():
    return kern.liabilities(P, short_rate(), data.base_rate()) * (1.0 + date_step * v)


def _add_trial_cells(space, module):
    import inspect
    for name, f in inspect.getmembers(module, inspect.isfunction):
        if f.__module__ == module.__name__ and name not in TRIAL_CELLS_EXCLUDE:
            space.new_cells(name, f)


def build_model(params=None, name='XLEV', layouts=('L2',), rtol=1e-6, paths=None, sweep=40,
                dates=(0,), date_step=0.02):
    import modelx as mx
    P = dict(sbadata.PARAMS, **(params or {}))
    m = mx.new_model(name)
    path_ids = tuple(range(len(sbadata.SHIFTS))) if paths is None else tuple(paths)
    sweep_fracs = tuple(float(x) for x in np.linspace(0.9, 1.1, sweep))
    common = {'P': P, 'T': P['T'], 'cost': P['cost'], 'step': P['step'], 'np': np,
              'kern': kern, 'sbadata': sbadata}
    data = m.new_space_from_module(data_cells, name='Data', refs=common)
    prefs = {**common, 'data': data, 'solverlib': solverlib, 'solve_rtol': rtol, 'xlmon': xlmon,
             'sweep_fracs': sweep_fracs, 'path_ids': path_ids}

    if 'L2' in layouts:
        path = m.new_space_from_module(path_cells, name='Path',
                                       formula=lambda k, strat, method: None, refs=prefs)
        path.new_cells('solve', _l2_solve)
        trial = path.new_space('Trial', formula=lambda b: {'refs': {'path': pspace}})
        _add_trial_cells(trial, trial_cells)
        trial.pspace = path            # relative: Path.Trial in item Path[k..] -> Path[k..]
        trial.path = None
        for n, x in {**common, 'data': data}.items():   # a child Space does not see the
            setattr(trial, n, x)                         # parent's References, only its params
        path.set_collect(over={'k': 'path_ids'}, outputs=_path_outputs)

    if 'L3' in layouts:
        pc = m.new_space_from_module(path_cells, name='PathC',
                                     formula=lambda k, strat, method: None, refs=prefs)
        _add_trial_cells(pc, trialc_cells)
        pc.new_cells('solve', _l3_solve)
        pc.set_collect(over={'k': 'path_ids'}, outputs=_path_outputs)

    if 'L1' in layouts or 'L4' in layouts:
        pd = m.new_space_from_module(path_cells, name='PathD', formula=lambda k: None, refs=prefs)
        td = m.new_space_from_module(trial_cells, name='TrialD',
                                     formula=lambda k, b, strat, dummy: {'refs': {'path': PathD[k]}},
                                     refs={**common, 'data': data, 'PathD': pd, 'path': None})
        td.set_collect(over={'dummy': 'one'}, outputs=_trial_outputs)
        pd.TrialD = td
        pd.new_cells('solve', _l1_solve)

    if 'L4' in layouts:
        pn = m.new_space_from_module(path_cells, name='PathN',
                                     formula=lambda k, strat, method: None,
                                     refs={**prefs, 'TrialD': m.TrialD})
        pn.new_cells('solve', _l4_solve)
        pn.set_collect(over={'k': 'path_ids'}, outputs=_path_outputs)

    if 'L5' in layouts:
        # P-CHILD: L2 with collect at both levels; nothing released by hand
        pk = m.new_space_from_module(path_cells, name='PathK',
                                     formula=lambda k, strat, method: None, refs=prefs)
        pk.new_cells('solve', _l5_solve)
        tk = pk.new_space('Trial', formula=lambda b, dummy: {'refs': {'path': pspace}})
        _add_trial_cells(tk, trial_cells)
        tk.pspace = pk
        tk.path = None
        tk.one = (0,)
        for n, x in {**common, 'data': data}.items():
            setattr(tk, n, x)
        tk.set_collect(over={'dummy': 'one'}, outputs=_trial_outputs)
        pk.set_collect(over={'k': 'path_ids'}, outputs=_path_outputs)

    if 'V5' in layouts:
        # P-CHILD: three levels, collect at each: Val over dates, Val.Path over k, Trial per trial
        val = m.new_space('ValK', formula=lambda v, strat, method: None)
        val.dates = tuple(dates)
        val.new_cells('reqs', _v5_reqs)
        vp = val.new_space('Path', formula=lambda k: None)
        for n, f in __import__('inspect').getmembers(path_cells, __import__('inspect').isfunction):
            if f.__module__ == path_cells.__name__:
                vp.new_cells(n, f)
        for n, x in {**prefs, 'date_step': date_step}.items():
            setattr(vp, n, x)
        vp.liab.formula = _val_path_liab
        vp.new_cells('solve', _l5_solve)
        vp.set_collect(over={'k': 'path_ids'}, outputs=_path_outputs)
        vt = vp.new_space('Trial', formula=lambda b, dummy: {'refs': {'path': pspace}})
        _add_trial_cells(vt, trial_cells)
        vt.pspace = vp
        vt.path = None
        vt.one = (0,)
        for n, x in {**common, 'data': data}.items():
            setattr(vt, n, x)
        vt.set_collect(over={'dummy': 'one'}, outputs=_trial_outputs)
        val.set_collect(over={'v': 'dates'}, outputs=_val_outputs)

    if 'V3' in layouts:
        val = m.new_space('Val', formula=lambda v, strat, method: None)
        val.dates = tuple(dates)
        val.path_ids = path_ids
        val.xlmon = xlmon
        val.new_cells('reqs', _val_reqs)
        vp = val.new_space('Path', formula=lambda k: None)
        for n, f in __import__('inspect').getmembers(path_cells, __import__('inspect').isfunction):
            if f.__module__ == path_cells.__name__:
                vp.new_cells(n, f)
        for n, x in {**prefs, 'date_step': date_step}.items():
            setattr(vp, n, x)
        vp.liab.formula = _val_path_liab
        vp.new_cells('solve', _l2_solve)
        vt = vp.new_space('Trial', formula=lambda b: {'refs': {'path': pspace}})
        _add_trial_cells(vt, trial_cells)
        vt.pspace = vp
        vt.path = None
        for n, x in {**common, 'data': data}.items():
            setattr(vt, n, x)
        val.set_collect(over={'v': 'dates'}, outputs=_val_outputs)
    return m


SPACES = ('Data', 'Path', 'PathC', 'PathD', 'TrialD', 'PathN', 'Val', 'PathK', 'ValK')


def retained(m):
    """Retained objects per Space after a run: items, collect results, cached Cells values."""
    out = {}
    for name in SPACES:
        sp = getattr(m, name, None)
        if sp is None:
            continue
        if hasattr(sp, '_impl'):                       # live modelx
            runner = sp._impl.collect_runner
            out[name] = {'items': len(sp.itemspaces),
                         'collect_results': len(runner.data) if runner is not None else None,
                         'cells_values': sum(len(c) for c in sp.cells.values())}
        else:                                          # exported / compiled
            out[name] = {'items': len(getattr(sp, '_mx_itemspaces', {}) or {}),
                         'collect_results': len(getattr(sp, '_mx_collect_cache', {}) or {})}
    if hasattr(m, '_impl'):
        out['graph_nodes'] = len(m._impl.tracegraph)
    return out
