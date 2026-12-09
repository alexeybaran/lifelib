import modelx as mx

m = mx.read_model('lib/ALMBlocks', name='R1')
R1 = m.new_space('R1', bases=[m.Book, m.Market, m.Liabilities, m.Strategy, m.Outputs, m.Run],
                 formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
import stubcore as core
from mistake_code import sweep_bad
R1.between = [core.prorata_funding, sweep_bad]
res = R1[0].result()
