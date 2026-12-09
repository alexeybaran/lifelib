"""E1 assembly layer: modelx Spaces as blocks, composed by inheritance and references
(lifelib style).  ``install(model)`` adds the library's base Spaces to the user's model; the
user derives a Space from the blocks wanted and sets its References (inputs).

Blocks and the names each defines (a derived Space resolves names by modelx's MRO):
  Run              result(), state(t), month(t), policies(), rates(); refs core, months,
                   floor, seed; needs book, liab_cf, strategy(), between(), outputs()
  FixedProportions strategy(); ref weights
  Optimised        strategy(); needs ref problem
  ProRataFunding   between()                 -> [prorata funding]
  Aggregated       outputs(); ref by         -> [aggregated(by)]
  Detail           outputs(); refs by, detail_year -> [aggregated(by), detail(year)]
  MultiPath        rates(); ref npaths; the derived Space needs a formula with ``path``
"""
import stubcore as core


# ------------------------------------------------------------------ Run
def result():
    return core.run(book, rates(), liab_cf, policies(), strategy(), months)[0]


def state(t):
    return core.run(book, rates(), liab_cf, policies(), strategy(), months, stop=t)[1]


def month(t):
    return core.month(book, rates(), liab_cf, policies(), strategy(), t)


def policies():
    return core.Policies(between(), outputs(), floor)


def rates():
    return core.paths(1, seed)[0]


# ------------------------------------------------------------------ blocks
def strategy_fixed():
    return core.FixedProportions(weights)


def strategy_optimised():
    return core.Optimised(problem)


def between_funding():
    return [core.prorata_funding]


def outputs_aggregated():
    return [core.aggregated(by)]


def outputs_detail():
    return [core.aggregated(by), core.detail(detail_year)]


def rates_multipath():
    return core.paths(npaths, seed)[path]


BLOCKS = {
    'Run': (dict(result=result, state=state, month=month, policies=policies, rates=rates),
            dict(core=core, months=core.MONTHS, floor=0.01, seed=7)),
    'FixedProportions': (dict(strategy=strategy_fixed), dict(weights=None)),
    'Optimised': (dict(strategy=strategy_optimised), {}),
    'ProRataFunding': (dict(between=between_funding), {}),
    'Aggregated': (dict(outputs=outputs_aggregated), dict(by='cls')),
    'Detail': (dict(outputs=outputs_detail), dict(by='cls', detail_year=0)),
    'MultiPath': (dict(rates=rates_multipath), dict(npaths=9)),
}


def install(model):
    """Add the library's blocks to ``model`` (one Space each, all under ``model.Lib``)."""
    lib = model.new_space('Lib')
    for name, (cells, refs) in BLOCKS.items():
        s = lib.new_space(name)
        for cname, f in cells.items():
            s.new_cells(cname, formula=f)
        for rname, v in refs.items():
            setattr(s, rname, v)
        s.core = core
    return lib
