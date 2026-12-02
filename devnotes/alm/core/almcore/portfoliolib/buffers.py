"""The cash buffer (owner, 2026-12-02, second refinement):

    "Assume offsetting of cashflow and margin movements.  Note that VM as of decision date is
     already settled, the focus is on how it changes over time and under stress."

As of node v, for the months h = 1 .. H of the window, on the forward view at v:

* ``CF(h)``  expected receipts of the held book (every leg: the derivatives' own settlements
  included) less expected liability payments in month v + h (expected, unshocked: the stress
  acts on margin only in v1);
* ``dVM_s(h) = MTM_s(v + h) - MTM(v)`` per netting set: the variation margin received (+) or
  paid (-) between v and v + h, ``MTM_s(v + h)`` the derivatives' value at the end of month
  v + h on the forward view (roll-down and settlements leaving the MTM) revalued under stress s
  (s = 'none' included, so the expected drift alone is covered); today's margin is settled, so
  only the change counts;
* ``net_s(h) = sum_{j <= h} CF(j) + agg(dVM_s(h))`` -- cash flows and margin offset;
  ``agg`` across netting sets: 'net' (sum, default) or 'gross' (received margin of one set does
  not offset another's payments: sum of the negative parts).

``buffer = max(0, -min_s net_s(H))`` ('total', default) or ``max(0, -min_{s, h} net_s(h))``
('peak').  With horizon points (a setting) ``h`` runs over the points only.
"""
from __future__ import annotations

import numpy as np


def margin_change(mtm_future, mtm0, netting='net'):
    """``agg(MTM_s(v + h) - MTM(v))``: [S, P] from ``mtm_future`` [S, P, NS] and ``mtm0`` [NS]
    ('net': summed over netting sets; 'gross': the negative parts only)."""
    d = np.asarray(mtm_future, float) - np.asarray(mtm0, float)[None, None, :]
    if netting == 'net':
        return d.sum(axis=2)
    if netting == 'gross':
        return np.minimum(d, 0.0).sum(axis=2)
    raise ValueError(f"netting must be 'net' or 'gross', not {netting!r}")


def net_paths(cf, points, dvm):
    """``net_s(h)`` [S, P]: the cumulative expected cash flow at each point plus the margin
    change under each stress (``cf`` [H] monthly; ``points`` months 1..H; ``dvm`` [S, P])."""
    cum = np.cumsum(np.asarray(cf, float))
    at = cum[np.asarray(points, int) - 1]
    return at[None, :] + np.asarray(dvm, float)


def buffer_from(cf, points, mtm_future=None, mtm0=None, netting='net', mode='total'):
    """The buffer: ``max(0, -min_s net_s(H))`` ('total') or over every point ('peak').  Without
    derivatives (``mtm_future`` None) it is ``max(0, net expected outflow)``."""
    points = np.asarray(points, int)
    if mtm_future is None:
        dvm = np.zeros((1, len(points)))
    else:
        dvm = margin_change(mtm_future, mtm0, netting)
    n = net_paths(cf, points, dvm)
    if mode == 'total':
        return float(max(0.0, -n[:, -1].min()))
    if mode == 'peak':
        return float(max(0.0, -n.min()))
    raise ValueError(f"buffer window mode must be 'total' or 'peak', not {mode!r}")
