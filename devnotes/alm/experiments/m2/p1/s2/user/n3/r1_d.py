import modelx as mx
import numpy as np
import stubcore as core

m = mx.read_model('lib/R1Template', name='R1')
m.Run.book = core.read_book('../s1/data/book.csv')
m.Run.liab_cf = np.load('../s1/data/liab.npy')
m.Run.scen = core.paths(9, seed=7)
res = [m.Run[p].result() for p in range(9)]
