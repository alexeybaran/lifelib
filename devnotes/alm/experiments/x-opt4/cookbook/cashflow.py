"""(ii) Cash-flow matching over a liquidity ladder with a carry objective: the bonds' cash
flows plus the cash carried from year to year (reinvested at ``r``) cover the liabilities'
outflows in each of five years; the surplus at the end and the carry are maximised."""
from cookbook._common import Model, Index, A, NAMES
from cookbook import data
import numpy as np


def mandate(b, liab, budget=2500.0, r=0.02, carry_weight=0.1):
    years = Index('year', attrs=dict(year=np.arange(5), out=liab.outflows), key='year',
                  names=dict(year=('y1', 'y2', 'y3', 'y4', 'y5')))
    bonds = Index('bond', attrs=dict(price=b.price, carry=b.carry, cf=b.cf),
                  cols=dict(cf=years))
    m = Model('cash-flow matching')
    x = m.var('buy', bonds)
    carry_out = m.var('cash', years)                       # cash left at the end of each year
    carry_in = (1 + r) * carry_out.shift(1)               # ... arrives next year, with interest
    m.subject_to('budget', (A.price * x).sum() <= budget)
    m.subject_to('ladder', A.cf @ x + carry_in - carry_out == m.const(years, A.out))
    m.maximize(surplus=carry_out.sel(['y5']).sum(), carry=carry_weight * (A.carry * x).sum())
    return m


if __name__ == '__main__':
    print(mandate(data.bonds(), data.liabilities()).solve().report())
