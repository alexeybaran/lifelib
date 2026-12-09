import modelx as mx
import numpy as np
import lib_e1
import stubcore as core

m = mx.new_model('R1')
lib = lib_e1.install(m)
R1 = m.new_space('R1', bases=[lib.Run, lib.FixedProportions, lib.ProRataFunding, lib.Aggregated])
R1.book = core.read_book('data/book.csv')
R1.liab_cf = np.load('data/liab.npy')
R1.by = 'cls'
from mistake_code import sweep_bad
R1.sweep_bad = sweep_bad
R1.between.formula = lambda: [core.prorata_funding, sweep_bad]
res = R1.result()
