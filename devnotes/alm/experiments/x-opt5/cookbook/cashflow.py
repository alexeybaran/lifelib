"""(ii) Cash-flow matching over a liquidity ladder with a carry objective: the bonds' cash
flows plus the cash carried from year to year (reinvested at ``r``) cover the liabilities'
outflows in each of five years; the surplus at the end and the carry are maximised."""
from cookbook._common import LpProblem, LpMaximize, LpVariable, lpDot, Index
from cookbook import data
import numpy as np


def mandate(b, liab, budget=2500.0, r=0.02, carry_weight=0.1):
    years = Index('year', attrs=dict(year=np.arange(5), out=liab.outflows), key='year',
                  names=dict(year=('y1', 'y2', 'y3', 'y4', 'y5')))
    bonds = Index('bond', attrs=dict(price=b.price, carry=b.carry, cf=b.cf),
                  cols=dict(cf=years))
    prob = LpProblem('cash-flow matching', LpMaximize)
    x = LpVariable.dicts('buy', bonds, lowBound=0)
    carry_out = LpVariable.dicts('cash', years, lowBound=0)      # cash left at the end of a year
    carry_in = (1 + r) * carry_out.shift(1)                     # ... arrives next year, with interest
    prob += lpDot(bonds.price, x) <= budget, 'budget'
    prob += lpDot(bonds.cf, x) + carry_in - carry_out == years.out, 'ladder'
    prob.setObjective(surplus=carry_out['y5'], carry=carry_weight * lpDot(bonds.carry, x))
    return prob


if __name__ == '__main__':
    prob = mandate(data.bonds(), data.liabilities())
    prob.solve()
    print(prob.solution.report())
