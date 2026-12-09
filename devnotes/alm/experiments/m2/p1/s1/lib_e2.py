"""E2 assembly layer: builder functions.  ``new_model`` makes a modelx model with one Space
``Run``; each library offers ``add_...(model, ...)``; the run is the Cell ``Run.result()``
(A2s loop in one call), any month's carry the Cell ``Run.state(t)`` (re-run on demand), a
month's identities as a policy sees them ``Run.month(t)``.  Nine paths: ``Run[p]``."""
import modelx as mx

import stubcore as core
from stubcore import aggregated, detail, prorata_funding  # noqa: F401  (offered to users)


def fixed_proportions(weights=None, column='cls'):
    return core.FixedProportions(weights, column)


def optimised(problem, solver=None, column='cls'):
    return core.Optimised(problem, solver, column)


# ------------------------------------------------------------------ the Cells of Run

def result():
    return core.run(book, rates(), liab_cf, policies(), strategy, months)[0]


def state(t):
    return core.run(book, rates(), liab_cf, policies(), strategy, months, stop=t)[1]


def month(t):
    return core.month(book, rates(), liab_cf, policies(), strategy, t)


def policies():
    return core.Policies(list(between), list(outputs), floor)


def rates():
    return scen[0]


def rates_of_path():
    return scen[path]


# ------------------------------------------------------------------ builders

def new_model(name='ALM'):
    m = mx.new_model(name)
    s = m.new_space('Run')
    for f in (result, state, month, policies, rates):
        s.new_cells(f.__name__, formula=f)
    s.core = core
    s.book = s.liab_cf = s.scen = s.strategy = None
    s.between, s.outputs = [], []
    s.floor, s.months = 0.01, core.MONTHS
    return m


def add_book(model, book):
    """``book``: a ``Table`` or a CSV path."""
    model.Run.book = core.read_book(book) if isinstance(book, str) else book


def add_market(model, seed=7, paths=1):
    model.Run.scen = core.paths(paths, seed)
    if paths > 1:
        model.Run.formula = lambda path: None
        model.Run.rates.formula = rates_of_path


def add_liabilities(model, cash_flows):
    model.Run.liab_cf = cash_flows


def add_strategy(model, strategy):
    model.Run.strategy = strategy


def add_policy(model, policy):
    """Between-decision policy, applied after those added before it."""
    model.Run.between = model.Run.between + [policy]


def add_output(model, reducer):
    model.Run.outputs = model.Run.outputs + [reducer]
