# Run in a trusted, disposable checkout from the lifelib root with Python 3.12 and NumPy.
from pathlib import Path
import json, shutil, sys, tempfile
import numpy as np
study = Path("devnotes/platform-study").resolve()
sys.path.insert(0, str(study / "verified"))
from oracle import Model

book = study / "round2/unseen-inputs"
schema = json.loads((book / "results.json").read_text())
col = schema["quantities"].index
ids = np.fromfile(book / "data/point_id.bin", "<i8")
def row(pid):
    i, = np.flatnonzero(ids == pid)
    return int(i)

def project(data, **refs):
    m = Model(book, data, False)
    m.refs.update(refs)
    return m.project(schema, [])[0]

def fee_ledger(base, total):
    delta = (base[:, col("grace_mth")] > 0) * base[:, col("pols_if")] / 8
    assert np.count_nonzero(delta) == 13
    np.testing.assert_allclose(delta.sum(), total, rtol=0, atol=1e-10)
    wanted = base.copy()
    wanted[:, col("expenses")] += delta
    wanted[:, col("net_cf")] -= delta
    print("S-fee", ids[(delta != 0).any(axis=1)].tolist(), float(delta.sum()))
    return wanted

base = project(book)
assert base.shape == (9, 15, 757)
np.testing.assert_allclose(base.sum(axis=(0, 2)),
    [schema["totals_shipped"][k] for k in schema["quantities"]], atol=1e-6, rtol=1e-10)
shipped_fee = fee_ledger(base, 0.3174456796368106)
with tempfile.TemporaryDirectory() as work:
    other = Path(work) / "book"
    shutil.copytree(book, other)
    path = other / "data/wd_pp.bin"
    values = np.fromfile(path, "<f8")
    assert values[row(1)] == 0
    values[row(1)] = 100.0
    values.tofile(path)
    alt = project(other)
    assert ids[(alt != base).any(axis=(1, 2))].tolist() == [1]
    diff = [int(np.count_nonzero(alt[:, col(k)] != base[:, col(k)]))
            for k in ("withdrawals", "sg_pp", "status", "grace_mth", "is_guar_active")]
    print("S-alt", diff)
    assert diff == [79, 432, 5, 4, 3]
    alternate_fee = fee_ledger(alt, 0.3213987511539038)
g = project(book, grace_months=3)
i = row(5)
assert g[i, col("grace_mth"), :3].tolist() == [2, 3, 0]
assert g[i, col("status"), :3].tolist() == [3, 3, 4]
change = (g[:, col("net_cf")] - base[:, col("net_cf")]).sum()
np.testing.assert_allclose(change, -6367.646437689196, rtol=0, atol=1e-6)
tax = project(book, premium_tax_rate=1/64)
charge = base[:, col("premiums")] / 64
assert np.count_nonzero(charge) == 150
np.testing.assert_allclose(tax[:, col("premium_taxes")], charge)
np.testing.assert_allclose(tax[:, col("net_cf")], base[:, col("net_cf")] - charge,
                           rtol=1e-10, atol=1e-6)
print("S-grace", float(change), "S-tax", float(charge.sum()))
