"""The cash buffer (owner, 2026-12-02, as corrected):

    buffer(v) = max(0, net expected cash outflow over the next H months, as of node v)
              + max(0, the margin call under the named combined stresses at v)

* **Net expected cash outflow**: liability payments expected in each month of the window less
  the receipts expected from the held book -- every leg, the derivatives' own settlements
  included (net swap coupons, FX forward settlements: receipts > 0, payments < 0) -- all as of
  the node (no look-ahead).  ``'total'`` (default): the window's sum; ``'peak'``: the largest
  cumulative net outflow reached within the window.
* **Stressed margin**: the existing mechanism (``portfoliolib.buffer``: the worst named stress
  revalued per netting set, net or gross; or the linear estimate x a multiplier).
* The two parts are floored separately: a cash-flow surplus does not offset the stressed call
  unless ``offset=True``.
"""
from __future__ import annotations

import numpy as np


def net_outflows(liab, receipts):
    """Net expected outflow per month of the window (> 0: cash leaves)."""
    return np.asarray(liab, float) - np.asarray(receipts, float)


def cashflow_part(liab, receipts, mode='total'):
    """The cash-flow part, before flooring: the window's total net outflow ('total') or the
    largest cumulative net outflow within it ('peak', >= 0)."""
    o = net_outflows(liab, receipts)
    if mode == 'total':
        return float(o.sum())
    if mode == 'peak':
        return float(max(0.0, np.cumsum(o).max())) if len(o) else 0.0
    raise ValueError(f"buffer window mode must be 'total' or 'peak', not {mode!r}")


def combined(cashflow, stressed_call, offset=False):
    """``max(0, cash-flow part) + max(0, stressed call)``; with ``offset`` a cash-flow surplus
    reduces the stressed call: ``max(0, cash-flow part + stressed call)``."""
    if offset:
        return float(max(0.0, cashflow + max(0.0, stressed_call)))
    return float(max(0.0, cashflow) + max(0.0, stressed_call))
