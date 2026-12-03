"""Collateral: the CSA table, the collateral position of a netting set, and buffer policies.

Owner's requirements (2026-12-02): cash variation margin per netting set at the model step
(v1); the structure must grow into separate CSAs and non-cash margining without being
rebuilt.  Hence:

* a **CSA table** keyed by netting-set **name** (books store the name; ``attach`` resolves it
  to a row): currency, the cash rate the balance earns, and reserved fields (threshold, MTA,
  eligible collateral classes and haircuts, settlement lag, reuse).  v1 reads ``ccy`` and
  ``rate_ccy`` only;
* the **collateral balance of a netting set is a position vector**: cash by currency
  ``[NS, C]`` plus (reserved) units of posted / received instruments (``CollateralUnits``);
* margin calls are computed **per netting set** and only then aggregated, so the liquidity
  buffer rule is a policy (``buffer``): net across agreements (owner's default) or gross.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class CSA:
    """One credit support annex.  ``ccy`` / ``rate_ccy`` are currency **names**."""
    name: str                        # the netting set's name (books refer to it)
    ccy: str                         # currency of cash collateral
    rate_ccy: str = ''               # cash rate the balance earns ('' : ccy's own)
    threshold: float = 0.0           # reserved
    mta: float = 0.0                 # reserved
    eligible: tuple = ('cash',)      # reserved: collateral classes
    haircuts: tuple = ()             # reserved
    settlement_lag_days: int = 0     # reserved
    reuse: bool = True               # reserved: received collateral may be re-used


@dataclass(frozen=True)
class CSATable:
    rows: tuple

    @property
    def n(self):
        return len(self.rows)

    @property
    def names(self):
        return tuple(r.name for r in self.rows)

    @property
    def key(self):
        return tuple((r.name, r.ccy, r.rate_ccy or r.ccy) for r in self.rows)

    def index(self, name):
        return self.names.index(name)

    def ccy(self, currencies):
        """Currency index (in ``currencies``) of each CSA's cash collateral."""
        return np.array([currencies.index(r.ccy) for r in self.rows], dtype=np.int64)

    def rate_ccy(self, currencies):
        return np.array([currencies.index(r.rate_ccy or r.ccy) for r in self.rows],
                        dtype=np.int64)


@dataclass(frozen=True)
class CollateralUnits:
    """Reserved: instrument units posted (< 0) or received (> 0) per netting set, by cohort.
    v1 holds none; a non-cash CSA would fill it and mark the posted units encumbered."""
    units: tuple = ()              # ((netting set, cohort, row, units), ...)


def vm_by_netting(mtm_post, coll_pre):
    """Variation margin received per netting set when collateral is reset to the MTM."""
    return mtm_post - coll_pre


def coll_matrix(by_ns, csa_ccy, C):
    """Cash collateral position [NS, C]: each netting set's balance in its CSA currency
    (``csa_ccy``: currency index per row).  Amounts are in that currency."""
    by_ns = np.asarray(by_ns, dtype=float)
    out = np.zeros((len(by_ns), C))
    out[np.arange(len(by_ns)), csa_ccy] = by_ns
    return out


def buffer(stressed_dmtm, mode='net'):
    """Liquidity buffer for margin calls from stressed changes of derivative MTM.

    ``stressed_dmtm``: [NS] for one stress or [S, NS] for named stresses (reporting currency;
    a fall in MTM is a margin call paid).  'net' (owner's default): calls and receipts net
    across netting sets; 'gross': each netting set's call counts and nothing received offsets
    it.  With several stresses the worst one sets the buffer."""
    d = np.atleast_2d(np.asarray(stressed_dmtm, dtype=float))
    if d.size == 0:
        return 0.0
    if mode == 'net':
        return float(max(0.0, (-d.sum(axis=1)).max()))
    if mode == 'gross':
        return float(np.maximum(0.0, -d).sum(axis=1).max())
    raise ValueError(mode)
