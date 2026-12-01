"""Thin numpy wrappers around bondkernel (allocation of outputs); used by the (a) Cells and tests."""
import numpy as np

import book as B

_DUMMY_K = np.zeros((1, 1, B.NSHOCK))


def unit_receipts(bk, r0=0, r1=None):
    r1 = len(bk['issue']) if r1 is None else r1
    out = np.zeros((r1 - r0, B.MONTHS))
    _kern().receipts(bk['row_ptr'], bk['f_month'], bk['f_amt'], r0, r1, out)
    return out


def unit_value(bk, mkt, r0=0, r1=None, d0=0, d1=B.NDATES):
    r1 = len(bk['issue']) if r1 is None else r1
    out = np.zeros((r1 - r0, d1 - d0))
    _kern().value_risk(bk['row_ptr'], bk['f_month'], bk['f_time'], bk['f_amt'], bk['zspread'],
                       bk['issue'], mkt['knots'], mkt['curve'], mkt['keys'], mkt['dec_months'],
                       mkt['val_time'], r0, r1, d0, d1, False, out, _DUMMY_K)
    return out


def unit_value_risk(bk, mkt, r0=0, r1=None, d0=0, d1=B.NDATES):
    r1 = len(bk['issue']) if r1 is None else r1
    v = np.zeros((r1 - r0, d1 - d0))
    k = np.zeros((r1 - r0, d1 - d0, B.NSHOCK))
    _kern().value_risk(bk['row_ptr'], bk['f_month'], bk['f_time'], bk['f_amt'], bk['zspread'],
                       bk['issue'], mkt['knots'], mkt['curve'], mkt['keys'], mkt['dec_months'],
                       mkt['val_time'], r0, r1, d0, d1, True, v, k)
    return v, k


def _kern():
    import bondkernel
    return bondkernel
