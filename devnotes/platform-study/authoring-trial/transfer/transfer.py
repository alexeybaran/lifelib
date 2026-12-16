"""Third nonblind transfer. MYGA, first 3 shipped rows and first 12 on-book
projection months, all original continuous columns. Add to active expenses
a scalar helper fee_by_amount(pols_if(t)) paying 0.1875 per in-force policy.
No change to annual logic or any other definition. Check the net ledger too.
"""
import numpy as np


def transfer(shipped, schema):
    result = np.fromfile(shipped / 'results_shipped.bin', '<f8').reshape(
        schema['points'], len(schema['quantities']), schema['T'])[:3, :, :12].copy()
    index = schema['quantities'].index
    fee = 3 * result[:, index('pols_if')] / 16
    assert np.count_nonzero(fee)
    result[:, index('expenses')] += fee
    result[:, index('net_cf')] -= fee
    return result
