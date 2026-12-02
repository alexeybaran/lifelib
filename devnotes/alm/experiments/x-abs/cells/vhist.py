"""Loan states on path s from the path view of Vec (rep. b)."""


def states(s):
    return Vec.collect(s * vpp).individual[0].st
