import modelx as mx
from blocks import AllInOne

m = mx.new_model('R1')
R1 = m.import_module(AllInOne, name='R1', refs=AllInOne.REFS, formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
R1.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], outputs(), floor)
res = R1[0].result()
