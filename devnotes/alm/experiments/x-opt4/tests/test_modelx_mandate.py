"""The mandate as a modelx Space: parameters and constraint blocks are Cells; overriding one
Cell changes the plan without copying the mandate; a rule's plan is checked against the
same named rows."""
import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
mx = pytest.importorskip('modelx')
from cookbook import data, modelx_mandate as mm         # noqa: E402


def test_mandate_as_cells():
    b = data.bonds()
    q = data.book(b)
    s = mm.build(mm.decision_data(b, q, data.liabilities(b, q)))
    try:
        base = s.solution()
        assert base.ok and set(s.mandate().cons) == {'cash', 'kr', 'issuer', 'turnover'}
        s.turnover_max.formula = lambda: 0.2                       # override a number
        tight = s.solution()
        assert tight.objective < base.objective - 1e-6
        tv = tight.row('turnover')
        assert tv['hi'][0] == pytest.approx(0.2 * s.D.total)
        s.blocks.formula = lambda: base_blocks() + (('eur cap', eur_cap),)   # add a block
        assert 'eur cap' in s.mandate().cons
        eur = s.solution()
        assert eur.ok
        assert eur.objective <= tight.objective + 1e-9
        # a rule's plan (buy the highest carry bond with all cash, sell nothing)
        buy = np.zeros(b.n)
        i = int(np.argmax(b.carry / b.price))
        buy[i] = 99.0 / (b.price[i] + b.cost[i])
        chk = s.mandate().check({'buy': buy, 'sell': np.zeros(b.n)})
        assert chk.violations and {v[0].split('[')[0] for v in chk.violations} <= \
            {'cash', 'kr', 'issuer', 'turnover', 'eur cap'}
        ok = s.mandate().check({'buy': eur['buy'], 'sell': eur['sell']})
        assert ok.ok and abs(ok.objective - eur.objective) < 1e-6
    finally:
        s.model.close()
