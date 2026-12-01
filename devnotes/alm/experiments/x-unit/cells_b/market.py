"""The curve observed after month t on the knot grid, and the key tenors; scalar Cells."""


def lnp(t, j):
    return float(curve[t, j])


def knot(j):
    return float(knots_arr[j])


def knot_month(j):
    return 0 if j == 0 else int(tenor_months[j - 1])


def seg(mm):
    """Segment j (knot j <= tau < knot j+1) of a tenor of mm whole months; the last one beyond."""
    j = 0
    while j < 29 and knot_month(j + 1) <= mm:
        j = j + 1
    return j


def key(j):
    return float(keys_arr[j])


def val_time(d):
    return float(valtime_arr[d])
