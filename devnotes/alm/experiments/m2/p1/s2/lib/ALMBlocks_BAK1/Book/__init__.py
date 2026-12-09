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

def book():                                   # Book
    ax.require(book_file=book_file)
    return core.read_book(book_file)


# ---------------------------------------------------------------------------
# References

core = ("Module", "stubcore")

np = ("Module", "numpy")

ax = ("Module", "almx")

book_file = None