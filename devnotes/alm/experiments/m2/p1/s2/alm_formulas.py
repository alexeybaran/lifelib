"""Cells formulas of the run, as an importable module (N2 passes them to ``new_cells``; N3's
template is made from them).  Names the formulas read are References of the Space: core
(the stub core module), ax (almx), book, liab_cf, scen, strategy, between, outputs, floor,
months; ``path`` is the ItemSpace parameter."""


def result():
    ax.require(book=book, liab_cf=liab_cf)
    return core.run(book, rates(), liab_cf, policies(), strategy, months)[0]


def state(t):
    return core.run(book, rates(), liab_cf, policies(), strategy, months, stop=t)[1]


def month(t):
    return core.month(book, rates(), liab_cf, policies(), strategy, t)


def policies():
    return core.Policies(list(between), list(outputs), floor)


def rates():
    return scen[path]


RUN = (result, state, month, policies, rates)


# ------------------------------------------------------------------ funding as Cells
def M():
    return {}


def need(t):
    return M()[t].floor - M()[t].cash


def sellable(t):
    m = M()[t]
    return np.where(m.bond & (m.qty > 0), m.value, 0.0)


def net(t):
    return sellable(t).sum() * (1.0 - core.COST)


def s(t):
    return min(need(t) / net(t), 1.0) if net(t) > 0 else 0.0


def dq(t):
    if need(t) <= 0:                 # zeros, not None: a Cell may not return None by default
        return 0.0 * M()[t].qty
    return -s(t) * np.where(sellable(t) > 0, M()[t].qty, 0.0)


FUNDING = (M, need, sellable, net, s, dq)
