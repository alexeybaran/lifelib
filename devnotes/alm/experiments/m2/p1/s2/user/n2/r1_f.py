import modelx as mx
import numpy as np
import alm_formulas
import almx
import stubcore as core

m = mx.new_model('R1')
Run = m.new_space('Run', formula=lambda path: None)
for f in alm_formulas.RUN:
    Run.new_cells(formula=f)
for f in alm_formulas.FUNDING:
    Run.new_cells(formula=f)
Run.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], list(outputs), floor)
Run.np = np
Run.core, Run.ax, Run.floor, Run.months = core, almx, 0.01, 600
Run.book = core.read_book('../s1/data/book.csv')
Run.liab_cf = np.load('../s1/data/liab.npy')
Run.scen = core.paths(1, seed=7)
Run.strategy = core.FixedProportions()
Run.between = [core.prorata_funding]
Run.outputs = [core.aggregated('cls')]
res = Run[0].result()
