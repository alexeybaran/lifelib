"""pytest: H13 oracle parity, risk parity, no look-ahead, compiled == pure Python, receipts."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import cases  # noqa: E402
import oracle  # noqa: E402
import risk_oracle  # noqa: E402
from xd import legbook, mkt, sched  # noqa: E402

TOL_VALUE = 1e-14      # per unit of notional (H13 asks 1e-10)
TOL_RISK = 1e-14


@pytest.mark.parametrize("par", [True, False])
def test_values_vs_quantlib(par):
    rows, _ = oracle.run(par)
    bad = [r for r in rows if r["abs_diff"] > TOL_VALUE]
    assert not bad, bad


def test_risk_vs_quantlib_and_par_basis_and_no_look_ahead():
    rows, book, con, names, t1 = risk_oracle.run()
    bad = [r for r in rows if r["abs_diff"] > TOL_RISK]
    assert not bad, bad[:3]
    m0, spot0 = cases.make_market(cases.T0, cases.zeros_at(cases.T0))
    s, q = risk_oracle.par_basis(book, con, "XCCY 7y EUR3M-15bp vs USD3M", m0, spot0)
    assert abs(s - q) < 1e-14
    assert risk_oracle.no_look_ahead(book, t1) == 0.0


def _dump(path):
    con = cases.contracts()
    book = legbook.prepare(list(con.values()))
    m, _ = cases.make_market(cases.T0, cases.zeros_at(cases.T0))
    out = legbook.value_risk(book, m)
    np.savez(path, *out)


def test_compiled_equals_pure_python(tmp_path):
    import xd
    if xd.KERNEL != "compiled":
        pytest.skip("compiled kernel not built")
    _dump(tmp_path / "c.npz")
    env = dict(os.environ, XD_PURE="1")
    code = (f"import sys; sys.path[:0]=[{str(HERE.parent)!r},{str(HERE)!r}]; "
            f"import test_xderiv as t; t._dump({str(tmp_path / 'p.npz')!r})")
    subprocess.run([sys.executable, "-c", code], env=env, check=True)
    a, b = np.load(tmp_path / "c.npz"), np.load(tmp_path / "p.npz")
    for k in a.files:
        np.testing.assert_allclose(a[k], b[k], rtol=1e-12, atol=1e-15)


def test_receipts_on_a_path():
    """R of a floating leg = (fixing + spread) x accrual x nominal in the month of payment,
    on the path's fixings; fixed flows land in their payment month."""
    con = cases.contracts()
    c = con["IRS 10y receiver, dual-curve"]
    book = legbook.prepare([c])
    m, _ = cases.make_market(sched.serial(2035, 2, 1), cases.zeros_at(cases.T0))
    R = legbook.receipts(book, m.fixings, 0, 130)
    a = book.a
    fl = 1
    lo, hi = a["lg_lo"][fl], a["lg_lo"][fl + 1]
    exp = np.zeros(130)
    for q in range(lo, hi):
        F = m.fixings.get(0, a["cf_fix"][q])
        exp[a["cf_month"][q]] += (F + a["cf_spr"][q]) * a["cf_acc"][q] * a["cf_nom"][q]
    np.testing.assert_allclose(R[fl], exp, rtol=0, atol=1e-16)
    assert abs(R[0].sum() - a["cf_amt"][a["lg_lo"][0]:a["lg_lo"][1]].sum()) < 1e-14
