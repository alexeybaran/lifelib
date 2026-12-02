"""Unit states of the revolving pool's new loans on path s (rep. b)."""


def states(s):
    return NewVec.collect(s * vpp).individual[0].st
