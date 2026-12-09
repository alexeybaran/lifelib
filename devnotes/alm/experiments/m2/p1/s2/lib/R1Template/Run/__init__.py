# modelx: pseudo-python
# This file is part of a modelx model.
# It can be imported as a Python module, but functions defined herein
# are model formulas and may not be executable as standard Python.

from modelx.serialize.jsonvalues import *

_formula = lambda path: None

_bases = []

_allow_none = None

_spaces = []

# ---------------------------------------------------------------------------
# Cells

def result():
    ax.require(book=book, liab_cf=liab_cf)
    return core.run(book, rates(), liab_cf, policies(), strategy, months)[0]


def state(t):
    return core.run(book, rates(), liab_cf, policies(), strategy, months, stop=t)[1]


def month(t):
    return core.month(book, rates(), liab_cf, policies(), strategy, t)


def policies():
    return core.Policies(list(between), list(outputs), floor)


def rates():
    return scen[path]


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


# ---------------------------------------------------------------------------
# References

core = ("Module", "stubcore")

np = ("Module", "numpy")

ax = ("Module", "almx")

book = None

liab_cf = None

scen = ("Pickle", 1)

strategy = ("Pickle", 2)

between = ("Pickle", 3)

outputs = ("Pickle", 4)

floor = 0.01

months = 600