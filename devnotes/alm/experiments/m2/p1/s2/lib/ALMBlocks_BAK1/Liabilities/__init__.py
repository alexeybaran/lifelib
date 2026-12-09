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

def liab_cf():                                # Liabilities
    ax.require(liab_file=liab_file)
    return np.load(liab_file)


# ---------------------------------------------------------------------------
# References

core = ("Module", "stubcore")

np = ("Module", "numpy")

ax = ("Module", "almx")

liab_file = None