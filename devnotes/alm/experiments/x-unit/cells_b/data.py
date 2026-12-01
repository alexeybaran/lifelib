"""Contract terms, one scalar Cell per attribute and row (inputs: numpy References)."""


def issue(i):
    return int(issue_arr[i])


def nflows(i):
    return int(term_arr[i]) // 6


def day(i):
    return int(day_arr[i])


def coupon(i):
    return float(coupon_arr[i])


def zspread(i):
    return float(zspread_arr[i])
