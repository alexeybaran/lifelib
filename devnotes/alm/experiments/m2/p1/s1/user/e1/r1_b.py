import modelx as mx
import numpy as np
import lib_e1
import stubcore as core

m = mx.new_model('R1')
lib = lib_e1.install(m)
R1 = m.new_space('R1', bases=[lib.Run, lib.FixedProportions, lib.ProRataFunding, lib.Detail])
R1.book = core.read_book('data/book.csv')
R1.liab_cf = np.load('data/liab.npy')
R1.by = 'cls'
R1.detail_year = 11
res = R1.result()
