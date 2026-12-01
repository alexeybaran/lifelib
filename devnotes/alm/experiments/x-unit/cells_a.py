"""Formulas of representation (a): Cells that call the batch kernel and return whole matrices."""


def contracts():
    return {'issue': issue_arr, 'term': term_arr, 'day': day_arr, 'coupon': coupon_arr,
            'zspread': zspread_arr, 'cohort': cohort_arr}


def market():
    return {'curve': curve, 'knots': knots_arr, 'keys': keys_arr, 'val_time': valtime_arr,
            'dec_months': decm_arr}


def prepared():
    """The CSR flow table of the whole book (prepared once)."""
    return bm.prepare(contracts())


def R():
    return kd.unit_receipts(prepared())


def V():
    return kd.unit_value(prepared(), market())


def VK():
    """(V, K) in one pass over the flows."""
    return kd.unit_value_risk(prepared(), market())


def K():
    return VK()[1]


def R_all():
    return R()


def vk_at(e):
    """(V[:, e], K[:, e, :]) of the whole table at one date."""
    v, k = kd.unit_value_risk(prepared(), market(), d0=e, d1=e + 1)
    return v[:, 0], k[:, 0, :]


def cohort_rows(c):
    lo = int(np.searchsorted(cohort_arr, c, side='left'))
    hi = int(np.searchsorted(cohort_arr, c, side='right'))
    return lo, hi


def cohort_book(c):
    """Prepared book of the instruments created at decision date c (rows are cohort-ordered)."""
    lo, hi = cohort_rows(c)
    return bm.prepare(bm.subset(contracts(), slice(lo, hi)))


def cohort_R(c):
    return kd.unit_receipts(cohort_book(c))


def cohort_vk(c, e):
    v, k = kd.unit_value_risk(cohort_book(c), market(), d0=e, d1=e + 1)
    return v[:, 0], k[:, 0, :]
