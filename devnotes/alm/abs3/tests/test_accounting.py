"""Accounting with tranches in the book (gate): the run's identities and the core's
independent plain-Python replay (``core/model/replay.py``: cash by currency, units by cohort,
collateral by netting set and currency, the opening, no short holding, no sale beyond the free
units) close every month, on path 0 and on the stress path, for runs holding, selling and
buying tranches with the rule and the optimiser, a hold run, and a forward view.  The replay
is the core's, unchanged: supplied rows enter it as their realised receipts (R) and values (V),
like any cohort.  Tolerances: the core's (cash and collateral 1e-12 relative to the largest
cash balance, units 1e-9, identities 1e-9 of the run's value).

Mutation tried (REPORT): a flow cohort's receipts taken one month late in the core's
``flowbook.receipts`` -- the replay still agrees with the model (it reads the same R), but the
known-answer test fails; an ABS sale booked without its bid-offer fee -- ``id_value`` fails."""
import math

import numpy as np
import pytest

import fixture as F

RUNS = [0, 1, 2, 3, 4, 5, 6]


def rows(R):
    return [R.month_row(t) for t in range(R.v0(), R.last() + 1)]


@pytest.mark.parametrize('s', [0, F.STRESS])
@pytest.mark.parametrize('r', RUNS)
def test_identities(m, s, r):
    R = m.Path[s].Run[r]
    rs = rows(R)
    bal = max(abs(x['value']) for x in rs if not math.isnan(x['value']))
    assert max(max(abs(v) for v in x['id_cash']) for x in rs) < 1e-9 * bal
    assert max(abs(x['id_value']) for x in rs if not math.isnan(x['id_value'])) < 1e-9 * bal
    assert max(x['id_units'] for x in rs) < 1e-9
    assert abs(R.id_opening()) < 1e-9 * bal


@pytest.mark.parametrize('s', [0, F.STRESS])
@pytest.mark.parametrize('r', RUNS + [7])
def test_replay(m, s, r):
    from model import replay
    if r == 7 and s != 0:
        pytest.skip('the forward view opens from run 0 on path 0')
    R = m.Path[s].Run[r]
    out = replay.replay(replay.trade_log(R))
    assert out['months_checked'] == R.last() - R.v0() + 1
    assert out['monthly_cash_rel'] < 1e-12 and out['monthly_units_abs'] < 1e-9
    assert out['monthly_coll_rel'] < 1e-12
    assert out['cash_rel'] < 1e-12 and out['units_abs'] < 1e-9 and out['coll_rel'] < 1e-12
    assert out['open_rel'] < 1e-12
    assert out['short_min'] >= -1e-9 and out['oversold_max'] <= 1e-9
    # tranches were in the book (held or bought)
    assert any(c < 0 or c >= 500_000 for c in R.qty(R.v0() - 1)) or \
        any(c >= 500_000 for t in range(R.v0(), R.last()) for c in R.qty(t))
