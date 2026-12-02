"""The cash buffer (owner, 2026-12-02, as simplified):

    buffer(v) = operating_cash x assets(v)
              + max(0, -[ sum_{h=1..H} CF(h) + min(0, min_s agg(MTM_s(v) - MTM(v))) ])

* ``CF(h)``: the expected cash flow of month v + h as of the node -- receipts of the assets
  (the held book's non-derivative legs) less liability payments; derivative settlements are
  not included;
* ``MTM_s(v) - MTM(v)``: the change of the derivatives' value per netting set under an
  instantaneous named stress at v (the stressed revaluation of ``Run.stress_dmtm``); ``agg``
  across netting sets is 'net' (sum, default) or 'gross' (the negative parts only); the worst
  stress counts, and only as a loss (capped at 0 from above): a book without derivatives or
  stresses contributes 0;
* the cash flows and the stressed value change offset before the single floor at 0;
* ``operating_cash`` x assets is added outside the bracket (the model's cash floor).
"""
from __future__ import annotations

import numpy as np


def value_change(dmtm, netting='net'):
    """``agg(MTM_s(v) - MTM(v))`` per stress: [S] from ``dmtm`` [S, NS]."""
    d = np.asarray(dmtm, float)
    if d.ndim == 1:
        d = d[None, :]
    if netting == 'net':
        return d.sum(axis=1)
    if netting == 'gross':
        return np.minimum(d, 0.0).sum(axis=1)
    raise ValueError(f"netting must be 'net' or 'gross', not {netting!r}")


def bracket(cf, dmtm=None, netting='net'):
    """``max(0, -[sum CF + min(0, min_s agg(dMTM_s))])``; without derivatives or stresses
    (``dmtm`` None or empty): ``max(0, net expected outflow)``."""
    total = float(np.sum(np.asarray(cf, float)))
    worst = 0.0
    if dmtm is not None and np.size(dmtm):
        worst = min(0.0, float(value_change(dmtm, netting).min()))
    return float(max(0.0, -(total + worst)))


def buffer(cf, assets, operating_cash=0.02, dmtm=None, netting='net'):
    """The whole buffer: operating cash on the assets plus the bracket."""
    return float(operating_cash * assets) + bracket(cf, dmtm, netting)
