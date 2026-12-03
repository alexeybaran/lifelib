"""Pricing targets on the core's projection (PREM-1), stated precisely.

**The business.**  A block of liability payments L(t), t = 0 .. T-1 (the core's liability
model on the path: here the run-off annuity or the MYGA block), is written for a single
premium p received at node 0.  The shareholders put in capital K0 = k_cap x LV(0) (LV: the
liability value at the opening on the path's discount role).  The run opens at node 0 with
net value p + K0 in the opening book's mix (``Scaled(amount=p + K0)``) and is projected on the
**base path** with the configuration's strategy: receipts, liability payments, the strategy's
trades, borrowing rolled forward at the cash rate if cash runs out.  Nothing is distributed
before the end: the shareholders' cash flows are -K0 at node 0 and S_T at node T, the net
value after the last month less the liability value then owed (0 after run-off).

**Targets** (residual = 0 at the answer; each is increasing in p):

* ``npv``: NPV_h(p) = -K0 + S_T(p) (1 + h)^(-T/12) = 0, at hurdle h (X-PREM's "NPV at the
  hurdle = 0");
* ``margin``: NPV_i(p) - m p = 0 at discount rate i: the profit margin on the premium (X-PREM's
  "PV(profit) = 5% x PV(premium) at 8%"; PV(premium) = p, a single premium at node 0);
* ``irr``: IRR(p) - h = 0, IRR = (S_T / K0)^(12/T) - 1 for the two-flow stream (the same root
  as ``npv`` at h; kept to show the solver on a target that is not affine where npv is).

**BEL-based price** (``bel_price``): p = BEL x (1 + margin), BEL the FW-1 funding solve's
answer for the same liabilities (the largest least opening amount over the nine paths): a
closed form once FW-1 has solved; no root.
"""
from __future__ import annotations

import math

TARGETS = ('npv', 'margin', 'irr')


def npv(K0, S_T, rate, T):
    return -K0 + S_T * (1.0 + rate) ** (-T / 12.0)


def irr(K0, S_T, T):
    if K0 <= 0.0:
        return math.inf
    if S_T <= 0.0:
        return -1.0
    return (S_T / K0) ** (12.0 / T) - 1.0


def residual(target, p, K0, S_T, T, hurdle=0.10, rate=0.08, margin=0.05):
    if target == 'npv':
        return npv(K0, S_T, hurdle, T)
    if target == 'margin':
        return npv(K0, S_T, rate, T) - margin * p
    if target == 'irr':
        return irr(K0, S_T, T) - hurdle
    raise ValueError(f'target must be one of {TARGETS}, not {target!r}')


def bel_price(bel, margin):
    """The BEL-based premium: FW-1's BEL x (1 + margin)."""
    return float(bel) * (1.0 + float(margin))
