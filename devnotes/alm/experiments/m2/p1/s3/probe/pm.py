"""Probe module for import_module: functions, imports, constants, a lambda, a private name."""
import numpy as np
from math import sqrt

X = 3
_hidden = 4


def f(t):
    return np.sqrt(t) + X


def g():
    return sqrt(4.0)


def h(t):
    return helper(t)


def helper(t):
    return t + 1


lam = lambda: 5  # noqa: E731
