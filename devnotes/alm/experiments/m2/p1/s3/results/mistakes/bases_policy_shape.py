import modelx as mx
from blocks import Book, Market, Liabilities, Strategy, Outputs, Run

m = mx.new_model('R1')
B = [m.import_module(b, refs=b.REFS) for b in (Book, Market, Liabilities, Strategy, Outputs, Run)]
R1 = m.new_space('R1', bases=B, formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
import stubcore as core
from mistake_code import sweep_bad
R1.between = [core.prorata_funding, sweep_bad]
res = R1[0].result()
