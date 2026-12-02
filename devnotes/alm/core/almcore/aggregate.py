"""Aggregation across paths, shocks and blocks (framework-neutral call 5).

A collect over paths (``Path.collect()`` in the model) returns, per coordinate, the declared
outputs of that path (``individual``) and their sums (``sum``).  ``reduce`` turns the
individual outputs into one statistic per key -- mean, max, min, a quantile, or any callable
-- optionally within **blocks** (named groups of coordinates: a framework's fungible units,
scenario buckets, shock groups).  Plain Python over the collect result: no modelx object.
"""
from __future__ import annotations

import numpy as np


def _stat(values, how):
    v = np.asarray(values, dtype=float)
    if callable(how):
        return float(how(v))
    if how == 'mean':
        return float(v.mean())
    if how == 'max':
        return float(v.max())
    if how == 'min':
        return float(v.min())
    if how == 'sum':
        return float(v.sum())
    if isinstance(how, tuple) and how[0] == 'quantile':
        return float(np.quantile(v, how[1]))
    raise ValueError(f'unknown reduction {how!r}')


def series(individual, name, coords=None):
    """{coordinate: {key: value}} of output ``name`` (a dict output, or a scalar as key None)."""
    coords = list(individual) if coords is None else list(coords)
    out = {}
    for c in coords:
        x = individual[c]
        x = x[name] if isinstance(x, dict) else getattr(x, name)
        out[c] = x if isinstance(x, dict) else {None: x}
    return out


def reduce(individual, name, how='mean', blocks=None):
    """Reduce output ``name`` over coordinates, key by key: ``{key: statistic}``; with
    ``blocks`` ({block: coordinates}) one such dict per block."""
    if blocks is not None:
        return {b: reduce({c: individual[c] for c in cs}, name, how) for b, cs in blocks.items()}
    s = series(individual, name)
    keys = list(next(iter(s.values())))
    out = {k: _stat([s[c][k] for c in s], how) for k in keys}
    return out[None] if list(out) == [None] else out
