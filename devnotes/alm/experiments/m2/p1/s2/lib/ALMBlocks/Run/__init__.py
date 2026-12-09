# modelx: pseudo-python
# This file is part of a modelx model.
# It can be imported as a Python module, but functions defined herein
# are model formulas and may not be executable as standard Python.

from modelx.serialize.jsonvalues import *

_formula = None

_bases = []

_allow_none = None

_spaces = []

# ---------------------------------------------------------------------------
# Cells

def result():                                 # Run
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months)[0]


def state(t):
    return core.run(book(), rates(), liab_cf(), policies(), strategy(), months, stop=t)[1]


def month(t):
    return core.month(book(), rates(), liab_cf(), policies(), strategy(), t)


def policies():
    return core.Policies(list(between), outputs(), floor)


# ---------------------------------------------------------------------------
# References

core = ("Module", "stubcore")

np = ("Module", "numpy")

ax = ("Module", "almx")

between = ("Pickle", 1)

floor = 0.01

months = 600