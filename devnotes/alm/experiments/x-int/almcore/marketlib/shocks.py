"""Shock definitions (plain data) and their application to one observed node.

A shock acts on the curve **nodes** of the context's date (and on FX spots); the context then
interpolates the shocked nodes.  Key tenors must be grid nodes, so a key-rate bump defined as
a triangular function of tenor is reproduced exactly between nodes by linear interpolation.

Rate bumps are additive in a stated compounding:

* ``continuous`` (default): z' = z + w(tau) * size on the continuously compounded zero rate;
* ``annual``: the annually compounded zero rate R = e^z - 1 is bumped, z' = ln(e^z + w size)
  (dv01_sec's convention: ``(P**(-1/tau) + bump)**(-tau)``).

With either, the five key-rate weights sum to one at every tenor, so the five bumps applied
together equal the parallel bump in the same compounding (tested).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

KEY_TENORS = (2.0, 5.0, 10.0, 20.0, 30.0)      # owner's decision D-M0 (assumed tenors)


@dataclass(frozen=True)
class Shock:
    kind: str = 'none'          # none | keyrate | parallel | spread | fx | basis | composite
    size: float = 1e-4
    key: int = -1               # keyrate: index into keys
    keys: tuple = KEY_TENORS    # keyrate: key tenors in years (must be grid nodes)
    ccy: Optional[str] = None   # rate shocks: currency (None: every currency)
    roles: Optional[tuple] = None   # explicit role names (overrides the default selection)
    bucket: Optional[str] = None    # spread: bucket label (None: every spread role)
    compounding: str = 'continuous'  # rate bumps: 'continuous' | 'annual'
    parts: tuple = ()           # composite: shocks applied in order
    label: str = ''

    def touches_fx(self):
        return self.kind == 'fx' or (self.kind == 'composite'
                                     and any(p.touches_fx() for p in self.parts))

    def name(self):
        if self.label:
            return self.label
        if self.kind == 'keyrate':
            return f'kr{self.keys[self.key]:g}y'
        return self.kind


def keyrate_weight(tau, keys, j):
    """Weight of key j at tenor tau (years): 1 below the first key for j = 0 and above the
    last key for the last j; triangular between neighbouring keys (dv01_sec's rule)."""
    tau = np.asarray(tau, dtype=float)
    node = keys[j]
    w = np.zeros_like(tau)
    left = keys[j - 1] if j > 0 else None
    right = keys[j + 1] if j < len(keys) - 1 else None
    below = tau <= node
    if left is None:
        w[below] = 1.0
    else:
        w[below] = np.maximum(0.0, (tau[below] - left) / (node - left))
    if right is None:
        w[~below] = 1.0
    else:
        w[~below] = np.maximum(0.0, (right - tau[~below]) / (right - node))
    return w


def _bump(z, w, size, compounding):
    if compounding == 'continuous':
        return z + w * size
    if compounding == 'annual':      # untouched where w == 0 (ln(e^z) is not z bit for bit)
        return np.where(w != 0.0, np.log(np.exp(z) + w * size), z)
    raise ValueError(compounding)


def _rate_roles(info, shock):
    if shock.roles is not None:
        return [info.role_index[r] for r in shock.roles]
    return [c for c, r in enumerate(info.roles)
            if r.kind in ('disc', 'proj') and (shock.ccy is None or r.ccy == shock.ccy)]


def apply(shock: Optional[Shock], info, z, fx):
    """Shocked copies of the node arrays z[C, G] and fx[K] (inputs are not modified)."""
    if shock is None or shock.kind == 'none':
        return z, fx
    z = np.array(z, dtype=np.float64, copy=True)
    fx = np.array(fx, dtype=np.float64, copy=True)
    _apply(shock, info, z, fx)
    return z, fx


def _apply(shock, info, z, fx):
    grid = info.grid
    k = shock.kind
    if k == 'composite':
        for part in shock.parts:
            _apply(part, info, z, fx)
    elif k == 'parallel':
        for c in _rate_roles(info, shock):
            z[c] = _bump(z[c], np.ones_like(grid), shock.size, shock.compounding)
    elif k == 'keyrate':
        cache = info.__dict__.setdefault('_weights', {})
        w = cache.get((shock.keys, shock.key))
        if w is None:
            missing = [t for t in shock.keys
                       if not np.any(np.isclose(grid, t, rtol=0, atol=1e-12))]
            if missing:
                raise ValueError(f'key tenors {missing} are not grid nodes')
            w = cache[(shock.keys, shock.key)] = keyrate_weight(grid, shock.keys, shock.key)
        for c in _rate_roles(info, shock):
            z[c] = _bump(z[c], w, shock.size, shock.compounding)     # weights cached per set
    elif k == 'spread':
        for c, r in enumerate(info.roles):
            if r.kind == 'spread' and (shock.bucket is None or r.bucket == shock.bucket) and (
                    shock.ccy is None or r.ccy == shock.ccy):
                z[c] = z[c] + shock.size
    elif k == 'basis':
        for c, r in enumerate(info.roles):
            if r.kind == 'disc' and (r.csa or r.ccy) != r.ccy and (
                    shock.ccy is None or r.ccy == shock.ccy):
                z[c] = z[c] + shock.size
    elif k == 'fx':
        for j, ccy in enumerate(info.currencies):
            if ccy != info.reporting_ccy and (shock.ccy is None or ccy == shock.ccy):
                fx[j] = fx[j] * (1.0 + shock.size)
    else:
        raise ValueError(f'unknown shock kind {k!r}')


def standard_set(info, size=1e-4, compounding='continuous', fx_size=0.01):
    """Base + five key rates + parallel + one spread shock per bucket + FX per currency +
    basis: the W2 snapshot list.  Index 0 is the base."""
    out = [Shock('none', label='base')]
    out += [Shock('keyrate', size=size, key=j, compounding=compounding)
            for j in range(len(KEY_TENORS))]
    out.append(Shock('parallel', size=size, compounding=compounding))
    buckets = sorted({r.bucket for r in info.roles if r.kind == 'spread'})
    out += [Shock('spread', size=size, bucket=b, label=f'spread:{b}') for b in buckets]
    out += [Shock('fx', size=fx_size, ccy=c, label=f'fx:{c}') for c in info.currencies
            if c != info.reporting_ccy]
    if any(r.kind == 'disc' and (r.csa or r.ccy) != r.ccy for r in info.roles):
        out.append(Shock('basis', size=size, label='basis'))
    return out
