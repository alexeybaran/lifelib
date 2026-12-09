import modelx as mx
import numpy as np
import lib_e1
import stubcore as core

m = mx.new_model('R1')
lib = lib_e1.install(m)
R1 = m.new_space('R1', bases=[lib.MultiPath, lib.Run, lib.FixedProportions, lib.ProRataFunding, lib.Aggregated],
                  formula=lambda path: None)
R1.book = core.read_book('data/book.csv')
R1.liab_cf = np.load('data/liab.npy')
R1.by = 'cls'
res = [R1[p].result() for p in range(9)]
