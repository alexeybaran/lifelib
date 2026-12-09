import modelx as mx
import numpy as np
import lib_e1
import stubcore as core
from user_code import max_yield

m = mx.new_model('R1')
lib = lib_e1.install(m)
R1 = m.new_space('R1', bases=[lib.Run, lib.Optimised, lib.ProRataFunding, lib.Aggregated])
R1.book = core.read_book('data/book.csv')
R1.liab_cf = np.load('data/liab.npy')
R1.by = 'cls'
R1.problem = max_yield
res = R1.result()
