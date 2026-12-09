import modelx as mx
from user_code import max_yield
from blocks import AllInOne

m = mx.new_model('R1')
R1 = m.import_module(AllInOne, name='R1', refs=AllInOne.REFS, formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
res = R1[0].result()
R1c = R1.copy(m, 'R1c')
R1c.problem = max_yield
res_c = R1c[0].result()
