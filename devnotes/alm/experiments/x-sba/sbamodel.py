"""Build the X-SBA modelx model on the unmodified baseline.

Spaces:

* ``Data``                       static: book, base curve, t0 unit values, sale order.
* ``Path[k]``                    ItemSpaces of a static Space: unit economics R, V and liability
                                 flows of path k (shared by every trial on k); ``solve`` runs
                                 the solver over ``Trial.collect``.
* ``Trial[k, b, strat, dummy]``  one inner portfolio run.  Collected over ``dummy`` on the
                                 one-element domain ``(0,)``: ``Trial.collect(k, b, strat)`` is a
                                 disposable trial (its private ItemSpace is released after its
                                 outputs are copied).  Its ``path`` comes from the Space formula.
* ``Trial2[k, bvec, strat]``     the same Cells collected over ``k`` with a tuple of per-path
                                 fundings (lockstep solves over all paths in one collect call).
* ``PathH[k, strat, dummy]`` / ``TrialH[h, b, strat, dummy]``  the "private path" variant: the
                                 path data lives in the private collect item of PathH and is
                                 passed to TrialH as a hashable handle object.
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
import data_cells, path_cells, trial_cells   # noqa: E402


def _trial_outputs():
    return {'sum': {'min_liq': min_liq(), 'min_dliq': min_dliq(), 'min_cash': min_cash(),
                    'borrow_months': borrow_months(), 'end_value': end_value()}}


def _trial2_outputs():
    return {'individual': {'min_liq': min_liq(), 'min_dliq': min_dliq(),
                           'min_cash': min_cash()}}


def _path_point(k):
    return None


def _trial_point(k, b, strat, dummy):
    return {'refs': {'path': Path[k]}}


def _trial2_point(k, bvec, strat):
    return {'refs': {'path': Path[k], 'b': bvec[k]}}


class PathHandle:
    """The funding-independent data of one path, hashed by identity.

    Exposes the same names as the Path Cells that Trial reads, so the Trial Cells run
    unchanged on it.
    """
    __slots__ = ('_R', '_V', '_PVt', '_liab', '_g', '_gb', '_d', '__weakref__')

    def __init__(self, R, V, PVt, liab, g, gb, d):
        self._R, self._V, self._PVt = R, V, PVt
        self._liab, self._g, self._gb, self._d = liab, g, gb, d

    def unit_pvtau(self):
        return self._PVt

    def unit_receipts(self):
        return self._R

    def unit_values(self):
        return self._V

    def liab(self):
        return self._liab

    def cash_growth(self):
        return self._g

    def borrow_growth(self):
        return self._gb

    def deflator(self):
        return self._d


def _pathh_point(k, strat, dummy):
    return None


def _trialh_point(h, b, strat, dummy):
    return {'refs': {'path': h}}


def _pathh_handle():
    return PathHandle(unit_receipts(), unit_values(), unit_pvtau(), liab(), cash_growth(),
                      borrow_growth(),
                      deflator())


def _pathh_requirement():
    return solverlib.least_feasible(
        lambda bb: TrialH.collect(handle(), bb, strat).sum.min_liq >= 0.0, 0.0, hi(),
        rtol=solve_rtol).x


def _pathh_sweep():
    total = 0.0
    for f in sweep_fracs:
        total += TrialH.collect(handle(), f * pv_liab(), strat).sum.min_liq
    return total


def _pathh_value():
    if sweep_fracs:
        return sweep()
    return requirement()


def _pathh_outputs():
    return {'sum': {'value': value()}}


def build_model(params=None, name='XSBA', variants=('E2', 'H'), rtol=1e-6):
    import modelx as mx
    P = dict(sbadata.PARAMS, **(params or {}))
    m = mx.new_model(name)
    if P['T'] % P['step']:
        raise ValueError('T must be a multiple of step')
    common = {'P': P, 'T': P['T'], 'cost': P['cost'], 'step': P['step'], 'np': np,
              'kern': kern, 'sbadata': sbadata}
    data = m.new_space_from_module(data_cells, name='Data', refs=common)
    path = m.new_space_from_module(path_cells, name='Path', formula=_path_point,
                                   refs={**common, 'data': data, 'solverlib': solverlib,
                                         'solve_rtol': rtol})
    trial = m.new_space_from_module(trial_cells, name='Trial', formula=_trial_point,
                                    refs={**common, 'data': data, 'Path': path, 'path': None})
    trial.set_collect(over={'dummy': trial.one}, outputs=_trial_outputs)
    path.Trial = trial
    if 'E2' in variants:
        t2 = m.new_space_from_module(trial_cells, name='Trial2', formula=_trial2_point,
                                     refs={**common, 'data': data, 'Path': path, 'path': None,
                                           'b': 0.0})
        t2.new_cells('paths', lambda: tuple(range(n_paths)))
        t2.n_paths = len(sbadata.SHIFTS)
        t2.set_collect(over={'k': t2.paths}, outputs=_trial2_outputs)
    if 'H' in variants:
        th = m.new_space_from_module(trial_cells, name='TrialH', formula=_trialh_point,
                                     refs={**common, 'data': data, 'path': None})
        th.set_collect(over={'dummy': th.one}, outputs=_trial_outputs)
        ph = m.new_space_from_module(path_cells, name='PathH', formula=_pathh_point,
                                     refs={**common, 'data': data, 'solverlib': solverlib,
                                           'solve_rtol': rtol, 'TrialH': th,
                                           'PathHandle': PathHandle, 'sweep_fracs': ()})
        del ph.solve
        ph.new_cells('one', lambda: (0,))
        ph.new_cells('handle', _pathh_handle)
        ph.new_cells('requirement', _pathh_requirement)
        ph.new_cells('sweep', _pathh_sweep)
        ph.new_cells('value', _pathh_value)
        ph.set_collect(over={'dummy': ph.one}, outputs=_pathh_outputs)
    return m


SPACES = ('Data', 'Path', 'Trial', 'Trial2', 'PathH', 'TrialH')


def tracked_space_counts(m):
    """Retained objects: ItemSpaces and collect results per Space (live or exported)."""
    out = {}
    for name in SPACES:
        sp = getattr(m, name, None)
        if sp is None:
            continue
        if hasattr(sp, '_impl'):                       # live modelx
            runner = sp._impl.collect_runner
            out[name] = {'items': len(sp.itemspaces),
                         'collect_results': len(runner.data) if runner is not None else None}
        else:                                          # exported / compiled
            out[name] = {'items': len(getattr(sp, '_mx_itemspaces', {}) or {}),
                         'collect_results': len(getattr(sp, '_mx_collect_cache', {}) or {})}
    return out
