"""Business labels of the mandate's rows (what a user of any library writes to name them)."""
from almopt.state import CCY, KEYS


def kr(R):
    return [f'kr[{CCY[j // R.J]},{KEYS[j % R.J]}]' for j in range(R.C * R.J)]


def ladder(R):
    return [f'ladder[{CCY[j // R.nb]},b{j % R.nb + 1}]' for j in range(R.C * R.nb)]


def ccy(k):
    return CCY[k]
