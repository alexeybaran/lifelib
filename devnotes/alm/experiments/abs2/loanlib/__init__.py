"""loanlib: generic loan amortisation engine + standard behavioural formulas (ABS-2).

engine     amortise(...)            contracts only; prepayment / default rates are inputs
behaviour  fill_prepay / fill_default / fill_severity and the scalar formulas they share
fused      project_std(...)         the standard formulas inside the loan loop (no tables)
api        Python driver: chunks, threads, buckets, convenience entry points
Compiled with build_lib.py (Cython pure-Python mode); without a build the .py files run as Python.
"""
