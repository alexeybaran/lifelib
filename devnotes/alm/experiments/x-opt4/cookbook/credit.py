"""(v) Credit quality and concentration: invest a budget for the highest yield with rating
buckets, issuer caps, a cap per (sector, rating) cell, a per-bond cap that applies only to BBB
bonds, issuer caps that exempt governments, and a minimum average rating written linearly (sum of score x value <= average x
total)."""
from cookbook._common import Model, Index, A, NAMES
from cookbook import data
import numpy as np

SCORE = np.array([1.0, 2.0, 3.0, 4.0])          # AAA = 1 ... BBB = 4


def mandate(b, budget=1000.0, avg_max=2.5, issuer_cap=0.15, bbb_cap=0.20, cell_cap=0.10,
            bbb_name_cap=0.05):
    bonds = Index('bond', attrs=dict(price=b.price, carry=b.carry, rating=b.rating,
                                     sector=b.sector, issuer=b.issuer, score=SCORE[b.rating]),
                  names=NAMES)
    m = Model('credit')
    x = m.var('buy', bonds)
    value = A.price * x
    m.subject_to('budget', value.sum() == budget)
    m.subject_to('bbb', value.where(A.rating == 'BBB').sum() <= bbb_cap * budget)
    m.subject_to('issuer', value.where(A.sector != 'govt').sum(by='issuer')
                 <= issuer_cap * budget)                       # governments exempt
    m.subject_to('cell', value.where(A.sector != 'govt').sum(by=('sector', 'rating'))
                 <= cell_cap * budget)
    m.subject_to('bbb name', value.where(A.rating == 'BBB') <= bbb_name_cap * budget)
    m.subject_to('avg rating', (A.score * value).sum() <= avg_max * value.sum())
    m.maximize(carry=(A.carry * x).sum())
    return m


if __name__ == '__main__':
    print(mandate(data.bonds(20)).solve().report())
