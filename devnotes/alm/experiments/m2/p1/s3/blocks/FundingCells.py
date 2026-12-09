"""Block FundingCells: pro-rata funding as Cells by month, for inspection; the month is read
from ``M()``, a dict filled by ``ax.cells_policy(M(), dq)``.  References: np, core."""
import numpy
import stubcore

REFS = dict(np=numpy, core=stubcore)


def M():
    return {}


def need(t):
    return M()[t].floor - M()[t].cash


def sellable(t):
    m = M()[t]
    return np.where(m.bond & (m.qty > 0), m.value, 0.0)


def net(t):
    return sellable(t).sum() * (1.0 - core.COST)


def s(t):
    return min(need(t) / net(t), 1.0) if net(t) > 0 else 0.0


def dq(t):
    if need(t) <= 0:                 # zeros, not None: a Cell may not return None by default
        return 0.0 * M()[t].qty
    return -s(t) * np.where(sellable(t) > 0, M()[t].qty, 0.0)
