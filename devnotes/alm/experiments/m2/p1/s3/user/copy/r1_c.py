import modelx as mx
from user_code import max_yield
from blocks import AllInOne

m = mx.new_model('R1')
R1 = m.import_module(AllInOne, name='R1', refs=AllInOne.REFS, formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
R1.problem = max_yield
res = R1[0].result()
