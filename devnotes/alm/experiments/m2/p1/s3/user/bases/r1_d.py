import modelx as mx
from blocks import Book, Market, Liabilities, Strategy, Outputs, Run

m = mx.new_model('R1')
B = [m.import_module(b, refs=b.REFS) for b in (Book, Market, Liabilities, Strategy, Outputs, Run)]
R1 = m.new_space('R1', bases=B, formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
R1.npaths = 9
res = [R1[p].result() for p in range(9)]
