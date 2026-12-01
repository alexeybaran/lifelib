"""X-SBA's nine-path funding solve written with scoped collect (P-SCOPE prototype).

Reuses X-SBA's model sources unchanged (``../x-sba``): the Cells of ``Path`` and ``Trial`` are
loaded from the same modules. Two Spaces are added:

* ``PathS[k, strat]``           collected over the prescribed paths ``k``. Its private item
                                holds the path's unit economics and runs the solver.
* ``TrialS[path, b, strat, dummy]``  one inner run; ``path`` is the PathS item itself, passed
                                as an argument. ``TrialS.collect(_space, b, strat)`` made from a
                                PathS item is a scoped call: its result is cached in that item
                                and released with it.

``PathS.collect(strat)`` keeps one result (nine answers); no driver code deletes anything.
"""
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
XSBA = HERE.parent / 'x-sba'
sys.path.insert(0, str(XSBA / 'cells'))
sys.path.insert(0, str(XSBA))

import numpy as np          # noqa: E402

import sbadata              # noqa: E402
import sbakernels as kern   # noqa: E402
import sbamodel             # noqa: E402
import solverlib            # noqa: E402
import path_cells, trial_cells   # noqa: E402


def _paths_point(k, strat):
    return None


def _trials_point(path, b, strat, dummy):
    return None


def _paths_solve():
    if method == 0:
        return solverlib.least_feasible(
            lambda bb: TrialS.collect(_space, bb, strat).sum.min_liq >= 0.0, 0.0, hi(),
            rtol=solve_rtol)
    return solverlib.root(
        lambda bb: TrialS.collect(_space, bb, strat).sum.min_dliq, 0.0, hi(), rtol=solve_rtol)


def _paths_sweep():
    total = 0.0
    for f in sweep_fracs:
        total += TrialS.collect(_space, f * pv_liab(), strat).sum.min_liq
    return total


def _paths_bench():
    """Seconds per scoped trial at the fundings bench_fracs x pv_liab (path data warmed)."""
    unit_receipts(), unit_values(), liab(), cash_growth(), borrow_growth(), deflator()
    out = []
    for f in bench_fracs:
        t = clock()
        TrialS.collect(_space, f * pv_liab(), strat).sum.min_liq
        out.append(clock() - t)
    return tuple(out)


def _paths_outputs():
    if bench_fracs:
        return {'individual': {'bench': bench()}}
    if sweep_fracs:
        return {'individual': {'value': sweep(), 'nfev': len(sweep_fracs)}}
    r = solve()
    return {'individual': {'x': r.x, 'lo': r.lo, 'nfev': r.nfev,
                           'at_x': TrialS.collect(_space, r.x, strat).sum.min_liq}}


def build_model(params=None, rtol=1e-6):
    m = sbamodel.build_model(params, name='XSBAS', variants=(), rtol=rtol)
    data, path = m.Data, m.Path
    P = data.P
    common = {'P': P, 'T': P['T'], 'cost': P['cost'], 'step': P['step'], 'np': np,
              'kern': kern, 'sbadata': sbadata}
    trials = m.new_space_from_module(trial_cells, name='TrialS', formula=_trials_point,
                                     refs={**common, 'data': data})
    trials.set_collect(over={'dummy': trials.one}, outputs=sbamodel._trial_outputs)
    paths = m.new_space_from_module(
        path_cells, name='PathS', formula=_paths_point,
        refs={**common, 'data': data, 'solverlib': solverlib, 'solve_rtol': rtol,
              'TrialS': trials, 'method': 0, 'sweep_fracs': (), 'bench_fracs': (),
              'clock': time.perf_counter, 'n_paths': len(sbadata.SHIFTS)})
    del paths.solve
    paths.new_cells('paths', lambda: tuple(range(n_paths)))
    paths.new_cells('solve', _paths_solve)
    paths.new_cells('sweep', _paths_sweep)
    paths.new_cells('bench', _paths_bench)
    paths.set_collect(over={'k': 'paths'}, outputs=_paths_outputs)
    return m


def retained(m):
    """Retained objects per Space: items, durable collect results, cached Cells values."""
    out = {}
    for name in ('Path', 'Trial', 'PathS', 'TrialS'):
        sp = getattr(m, name)
        runner = sp._impl.collect_runner
        out[name] = {'items': len(sp.itemspaces),
                     'collect_results': len(runner.data) if runner is not None else None,
                     'cells_values': sum(len(c) for c in sp.cells.values())}
    out['graph_nodes'] = len(m._impl.tracegraph)
    return out
