import modelx as mx
import numpy as np
import lib_e1
import stubcore as core
from user_code import sweep

m = mx.new_model('R1')
lib = lib_e1.install(m)
R1 = m.new_space('R1', bases=[lib.Run, lib.FixedProportions, lib.ProRataFunding, lib.Aggregated])
R1.book = core.read_book('data/book.csv')
R1.liab_cf = np.load('data/liab.npy')
R1.by = 'cls'
R1.sweep = sweep
R1.between.formula = lambda: [core.prorata_funding, sweep]
res = R1.result()
