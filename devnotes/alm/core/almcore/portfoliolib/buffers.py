"""The cash buffer sized as the net expected outflow over a window (owner, 2026-12-02):

    "Cash buffer should be sized as a net expected asset and liability cashflows and
     derivatives margin over the following 12 months."

All inputs are expectations **as of the node** (no look-ahead), by month of the window
k = 1 .. H, in the reporting currency:

* ``liab[k]``    liability payments expected in month k (> 0 paid);
* ``assets[k]``  receipts expected from the cash-instrument legs of the held book (> 0
  received; coupons, redemptions, floating coupons forward-projected, supplied rows' as-of-node
  expectations);
* ``settle[k]``  net settlements expected on the derivative legs (> 0 received);
* ``mtm0``       today's net derivative MTM (> 0: an asset, collateral held);
* ``df[k]``      discount factors to the end of month k on the reporting currency's curve.

Derivative margin: under the forward view the MTM after month k is the forward value of
today's MTM less that of the settlements already made, ``mtm_k = (mtm0 - sum_{j<=k}
settle_j df_j) / df_k``; the margin received in month k is ``mtm_k - mtm_{k-1}``.  So the
derivatives' net cash (settlements + margin) is their carry on the collateral, not their
settlements: a fully collateralised swap neither funds nor drains the buffer beyond it.

Net outflow in month k: ``o_k = liab_k - assets_k - settle_k - vm_k``.  The buffer is
``max(0, sum_k o_k)`` (``'total'``, the owner's rule, default) or the largest cumulative net
outflow reached in the window (``'peak'``, never less than 0).
"""
from __future__ import annotations

import numpy as np


def expected_margin(settle, mtm0, df):
    """Margin received in each month of the window (> 0 received) under the forward view."""
    settle = np.asarray(settle, float)
    df = np.asarray(df, float)
    if not len(df):
        return np.zeros(0)
    mtm = (mtm0 - np.cumsum(settle * df)) / df
    return np.diff(np.concatenate([[mtm0], mtm]))


def net_outflows(liab, assets, settle=None, mtm0=0.0, df=None):
    """Net expected outflow per month of the window (> 0: cash leaves)."""
    liab = np.asarray(liab, float)
    H = len(liab)
    assets = np.asarray(assets, float)
    settle = np.zeros(H) if settle is None else np.asarray(settle, float)
    df = np.ones(H) if df is None else np.asarray(df, float)
    vm = expected_margin(settle, mtm0, df)
    return liab - assets - settle - vm


def net_outflow_buffer(liab, assets, settle=None, mtm0=0.0, df=None, mode='total'):
    """The buffer: ``max(0, total net outflow)`` ('total') or the largest cumulative net
    outflow within the window ('peak')."""
    o = net_outflows(liab, assets, settle, mtm0, df)
    if mode == 'total':
        return float(max(0.0, o.sum()))
    if mode == 'peak':
        return float(max(0.0, np.cumsum(o).max())) if len(o) else 0.0
    raise ValueError(f"buffer window mode must be 'total' or 'peak', not {mode!r}")
