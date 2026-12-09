import modelx as mx
import numpy as np
import stubcore as core
from user_code import max_yield

m = mx.read_model('lib/R1Template', name='R1')
m.Run.book = core.read_book('../s1/data/book.csv')
m.Run.liab_cf = np.load('../s1/data/liab.npy')
m.Run.strategy = core.Optimised(max_yield)
res = m.Run[0].result()
