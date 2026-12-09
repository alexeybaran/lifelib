import modelx as mx
import numpy as np
import stubcore as core

m = mx.read_model('lib/R1Template', name='R1')
m.Run.book = core.read_book('../s1/data/book.csv')
m.Run.liab_cf = np.load('../s1/data/liab.npy')
m.Run.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], list(outputs), floor)
res = m.Run[0].result()
