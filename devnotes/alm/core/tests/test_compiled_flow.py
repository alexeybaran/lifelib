"""The one compiled model on runs that buy supplied rows (ABS-3): exported == compiled, inputs
bound at load (``model.compile.load_bound``).  No trace run bought a supplied row before, so
the compiled ``Decision.new_flow_cohort`` was typed from its int 0 and a compiled decision that
bought one raised.  The trace sample now buys them (runs TRACE_BASE + 13 / 14).  Skipped when
there is no compiled package (``bench/parity.py build``; ``model.export.compiled_dir``)."""
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'bench'))

from model import compile as cmp, export, universe as U  # noqa: E402

T = 36


def _compiled():
    d = export.compiled_dir()
    return d if (d / 'core_model_cy').is_dir() else None


def _collect(m):
    P = m.Path[0]
    out = {}
    for r in (0, 1):
        R = P.Run[r]
        rows = [R.month_row(t) for t in range(T)]
        out[r] = dict(cash=np.array([x['cash'] for x in rows]),
                      value=np.array([x['value'] for x in rows]),
                      flow=[np.asarray(R.decision(t)['flow_units'], float)
                            for t in range(T) if R.is_decision(t)])
    return out


@pytest.mark.skipif(_compiled() is None, reason='no compiled package (bench/parity.py build)')
def test_compiled_decision_buys_supplied_rows(tmp_path):
    import parity
    tb = cmp.TRACE_BASE
    tr = cmp.trace_specs(T, U.opening_book(), U.opening_weights())
    kw = dict(parity.kw(), specs={0: tr[tb + 13], 1: tr[tb + 14]}, flow_candidates=True,
              supplier=dict(offer_months=(11, 23)))
    export.export(tmp_path, T, **kw)
    ref = _collect(export.load(tmp_path, export.PKG))
    assert any(len(f) for r in ref.values() for f in r['flow']), 'no supplied row bought'
    got = _collect(export.load(tmp_path, export.PKG + '_cy'))       # the compiled, bound
    for r in ref:
        for k in ('cash', 'value'):
            np.testing.assert_allclose(got[r][k], ref[r][k], rtol=1e-9, atol=1e-6)
        assert len(got[r]['flow']) == len(ref[r]['flow'])
        for a, b in zip(got[r]['flow'], ref[r]['flow']):
            np.testing.assert_allclose(a, b, rtol=1e-9)
