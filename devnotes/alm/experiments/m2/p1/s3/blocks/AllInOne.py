"""Arrangement (ii): every formula of a run in one module (one Space when imported), so that
the Space can be copied (a copy does not keep bases).  Composing this module from the block
modules by ``from .Book import *`` does not work: import_module takes only functions defined in
the module itself.  References: REFS."""
import numpy
import almx
import stubcore

REFS = dict(core=stubcore, np=numpy, ax=almx, book_file=None, liab_file=None, npaths=1, seed=7,
            problem=None, weights=None, by='cls', detail_year=None,
            between=[stubcore.prorata_funding], floor=0.01, months=stubcore.MONTHS)


# ---------------------------------------------------------------- Book
def book():
    ax.require(book_file=book_file)
    return core.read_book(book_file)


# ---------------------------------------------------------------- Market
def rates():
    return core.paths(npaths, seed)[path]


# ---------------------------------------------------------------- Liabilities
def liab_cf():
    ax.require(liab_file=liab_file)
    return np.load(liab_file)


# ---------------------------------------------------------------- Strategy
def strategy():
    return core.Optimised(problem) if problem is not None else core.FixedProportions(weights)


# ---------------------------------------------------------------- Outputs
def outputs():
    o = [core.aggregated(by)]
    return o + [core.detail(detail_year)] if detail_year is not None else o


# ---------------------------------------------------------------- Run
def result():
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months)[0]


def state(t):
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months, stop=t)[1]


def month(t):
    return core.month(book(), rates(), liab_cf(), policies(), strategy(), t)


def policies():
    return core.Policies(list(between), outputs(), floor)


# ---------------------------------------------------------------- FundingCells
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
