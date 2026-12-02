"""Loan attributes, one scalar Cell per attribute and loan (inputs: numpy References a_*)."""


def kind(i):
    return int(a_kind[i])


def cpn0(i):
    return float(a_cpn0[i])


def margin(i):
    return float(a_margin[i])


def rfreq(i):
    return int(a_rfreq[i])


def floor_(i):
    return float(a_floor[i])


def cap(i):
    return float(a_cap[i])


def term(i):
    return int(a_term[i])


def age0(i):
    return int(a_age0[i])


def io(i):
    return int(a_io[i])


def fico(i):
    return float(a_fico[i])


def ltv(i):
    return float(a_ltv[i])


def sfee(i):
    return float(a_sfee[i])


def bal0(i):
    return float(a_bal0[i])
