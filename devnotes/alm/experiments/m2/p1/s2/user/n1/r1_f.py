import modelx as mx

m = mx.read_model('lib/ALMBlocks', name='R1')
R1 = m.new_space('R1', bases=[m.Book, m.Market, m.Liabilities, m.Strategy, m.Outputs, m.Run,
                                 m.FundingCells],
                 formula=lambda path: None)
R1.book_file = '../s1/data/book.csv'
R1.liab_file = '../s1/data/liab.npy'
R1.policies.formula = lambda: core.Policies([ax.cells_policy(M(), dq)], outputs(), floor)
res = R1[0].result()
