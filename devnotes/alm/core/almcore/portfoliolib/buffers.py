"""The cash buffer (owner, 2026-12-02, as simplified):

    buffer(v) = operating_cash x assets(v)
              + max(0, -min_s [ sum_{h=1..H} CF(h) + agg(MTM_s(v + H) - MTM(v)) ])

* ``CF(h)``: the expected cash flow of month v + h as of the node -- receipts of the held book
  (every leg: the derivatives' own settlements included) less liability payments (expected,
  unshocked: the stress acts on margin only in v1);
* ``MTM_s(v + H) - MTM(v)``: the variation margin received (+) or paid (-) between v and
  v + H per netting set -- the derivatives' value at the horizon on the forward view at v,
  under stress s (s = 'none' included, so the expected drift alone is covered), less today's
  value (its margin is already settled: only the change counts);
* cash flows and margin movements offset inside the bracket; ``agg`` across netting sets is
  'net' (sum, default) or 'gross' (the negative parts only: one set's receipts do not offset
  another's payments);
* ``operating_cash`` x assets is added outside the bracket (the model's cash floor).
"""
from __future__ import annotations

import numpy as np


def margin_change(mtm_h, mtm0, netting='net'):
    """``agg(MTM_s(v + H) - MTM(v))`` per stress: [S] from ``mtm_h`` [S, NS], ``mtm0`` [NS]."""
    d = np.asarray(mtm_h, float) - np.asarray(mtm0, float)[None, :]
    if netting == 'net':
        return d.sum(axis=1)
    if netting == 'gross':
        return np.minimum(d, 0.0).sum(axis=1)
    raise ValueError(f"netting must be 'net' or 'gross', not {netting!r}")


def bracket(cf, mtm_h=None, mtm0=None, netting='net'):
    """``max(0, -min_s [sum CF + agg(dVM_s)])``; without derivatives (``mtm_h`` None):
    ``max(0, net expected outflow)``."""
    total = float(np.sum(np.asarray(cf, float)))
    dvm = np.zeros(1) if mtm_h is None else margin_change(mtm_h, mtm0, netting)
    return float(max(0.0, -(total + dvm).min()))


def buffer(cf, assets, operating_cash=0.02, mtm_h=None, mtm0=None, netting='net'):
    """The whole buffer: operating cash on the assets plus the bracket."""
    return float(operating_cash * assets) + bracket(cf, mtm_h, mtm0, netting)
