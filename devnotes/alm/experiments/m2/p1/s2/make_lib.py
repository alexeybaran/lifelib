"""The library author's script: builds the two shipped models with modelx calls only and writes
them with ``mx.write_model``: lib/ALMBlocks (N1, base Spaces) and lib/R1Template (N3, a ready
model).  Run from this directory: PYTHONPATH=.:../s1 python make_lib.py"""
import modelx as mx
import numpy as np

import alm_blocks as b
import alm_formulas as f
import almx
import stubcore as core

COMMON = dict(core=core, np=np, ax=almx)


def space(m, name, cells, formula=None, **refs):
    s = m.new_space(name, formula=formula)
    for c in cells:
        s.new_cells(c.__name__, formula=c)
    for k, v in dict(COMMON, **refs).items():
        setattr(s, k, v)
    return s


def blocks():
    m = mx.new_model('ALMBlocks')
    space(m, 'Book', [b.book], book_file=None)
    space(m, 'Market', [b.rates], npaths=1, seed=7)
    space(m, 'Liabilities', [b.liab_cf], liab_file=None)
    space(m, 'Strategy', [b.strategy], problem=None, weights=None)
    space(m, 'Outputs', [b.outputs], by='cls', detail_year=None)
    space(m, 'Run', [b.result, b.state, b.month, b.policies],
          between=[core.prorata_funding], floor=0.01, months=core.MONTHS)
    space(m, 'FundingCells', f.FUNDING)
    mx.write_model(m, 'lib/ALMBlocks')


def template():
    m = mx.new_model('R1Template')
    space(m, 'Run', f.RUN + f.FUNDING, formula=lambda path: None,
          book=None, liab_cf=None, scen=core.paths(1, 7), strategy=core.FixedProportions(),
          between=[core.prorata_funding], outputs=[core.aggregated('cls')], floor=0.01,
          months=core.MONTHS)
    mx.write_model(m, 'lib/R1Template')


if __name__ == '__main__':
    blocks()
    template()
