import modelx as mx
import stubcore as core
from user_code import sweep
from blocks import AllInOne

m = mx.new_model('R1')
R1 = m.import_module(AllInOne, name='R1', refs=AllInOne.REFS, formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
R1.between = [core.prorata_funding, sweep]
res = R1[0].result()
