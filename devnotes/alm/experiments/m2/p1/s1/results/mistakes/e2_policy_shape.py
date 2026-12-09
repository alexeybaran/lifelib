import numpy as np
import lib_e2 as alm

m = alm.new_model('R1')
alm.add_book(m, 'data/book.csv')
alm.add_market(m, seed=7)
alm.add_liabilities(m, np.load('data/liab.npy'))
alm.add_strategy(m, alm.fixed_proportions())
alm.add_policy(m, alm.prorata_funding)
from mistake_code import sweep_bad
alm.add_policy(m, sweep_bad)
alm.add_output(m, alm.aggregated(by='cls'))
res = m.Run.result()
