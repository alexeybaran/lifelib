"""Path ids of derived scenario sets (framework-neutral call 1: a scenario set from the market
observed at a node).

* ``forward_id(s, v)``: the forward view from node ``v`` of path ``s`` -- history = path s up
  to v; later nodes forward-implied from the curves observed at v; credit spreads supplied by
  the scenario when the set has spread paths, otherwise graded to their long-term levels
  (``Scenarios.spread_view``; flat and forward-implied are settings).  Generated on demand.
* ``register(views, s, fn)``: any other set (a framework's prescribed paths, a stochastic set
  from a node, a stressed set): ``fn(Scenarios) -> (ScenarioSet, index)``; ``views`` is the
  dict passed to ``build_model(views_=...)``.
"""
import functools

FORWARD_BASE = 100_000_000


def forward_id(s, v):
    if not 0 <= v < 1000:
        raise ValueError('forward views are defined for nodes 0..999')
    return FORWARD_BASE + int(s) * 1000 + int(v)


def register(views, s, fn):
    if s in views:
        raise KeyError(f'path id {s} is already registered')
    views[s] = fn
    return s


def _shifted(base_id, v, horizon, k, shift_fn, n_paths, compounding, sc):
    """(set, index) of path k of a shifted set from (base_id, v): a module-level function so
    that a registered view pickles into an exported model."""
    from almcore.scenariolib import shifted
    base, i = sc.source(base_id)
    st = shifted(base, i, v, horizon, shift_fn, n_paths, compounding=compounding,
                 spread_view=sc.spread_view)
    return st, k


def shifted_views(views, first_id, base_id, v, horizon, shift_fn, n_paths, compounding='annual'):
    """Register the ``n_paths`` paths of a shifted set (e.g. a framework's prescribed paths)
    as ids first_id .. first_id + n_paths - 1."""
    for k in range(n_paths):
        register(views, first_id + k, functools.partial(_shifted, base_id, v, horizon, k,
                                                        shift_fn, n_paths, compounding))
    return tuple(range(first_id, first_id + n_paths))
