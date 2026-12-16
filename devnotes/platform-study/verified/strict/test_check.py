"""Generate synthetic fault injections. Never read a worker or a pilot schedule to build a candidate."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

if __package__:
    from .check import digest, run
else:
    from check import digest, run

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / "gpu-pilot/backends/precision/precision_check.py"
VA, DISC = "va_results.bin", "discrete_shipped.bin"
PV, DV, CS = "liability_pv.bin", "dv01.bin", "cs01.bin"


def spec(shape, per_policy=True, dtype="<f8"):
    return dict(shape=shape, dtype=dtype, per_policy=per_policy, exact=dtype != "<f8")


def declare(bump):
    n = 2 if bump else 23
    ids = [f"synthetic-{i}" for i in range(n)]
    files = ({
        PV: spec([n, 3, 13]), DV: spec([3, 12], False), CS: spec([3, 12], False)
    } if bump else {
        VA: spec([23, 20, 735]), DISC: spec([23, 22, 735], dtype="<i8")
    })
    return dict(revision="synthetic-faults-v1", bump_bp=bump, policy_ids=ids, files=files,
                input_sha256=digest(json.dumps([ids, bump]).encode()))


def emit(folder, plan, data):
    folder.mkdir()
    outputs = {}
    for name, arr in data.items():
        raw = arr.tobytes()
        (folder/name).write_bytes(raw)
        outputs[name] = dict(dtype=arr.dtype.str, shape=arr.shape, sha256=digest(raw))
    receipt = dict(manifest_sha256=digest(plan.read_bytes()), files=outputs,
                   policy_ids=json.loads(plan.read_bytes())["policy_ids"])
    (folder/"receipt.json").write_text(json.dumps(receipt))


def trial(bump, fault):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        plan, ref, cand = root/"manifest.json", root/"r", root/"c"
        schema = declare(bump)
        plan.write_text(json.dumps(schema, sort_keys=True))
        if bump:
            keys = np.tile(np.arange(1., 13.), (3, 1))
            pv = np.full((2, 3, 13), 100.)
            pv[:, :, 1:] -= keys/2
            data = {PV: pv, DV: keys, CS: -keys}
        else:
            data = {VA: np.zeros((23, 20, 735)), DISC: np.zeros((23, 22, 735), "<i8")}
            data[VA][:, 0, 0] = 100
            data[DISC][0, 0, 0] = 2**53 + 1
        if fault == "both_short":
            data[VA] = data[VA][:-1]
        if fault == "absent_pair":
            del data[DISC]
        emit(ref, plan, data)
        if fault == "death_spike":
            data[VA][0, 9, 1] = 1_000_000
        elif fault == "zero_leak":
            data[VA][0, 9, 1] = 1e-12
        elif fault == "nan":
            data[VA][0, 9, 1] = np.nan
        elif fault == "cancel":
            data[VA][:2, 0, 0] += [1., -1.]
        elif fault == "integer":
            data[DISC][0, 0, 0] -= 1
        elif fault == "missing":
            del data[VA]
        elif fault == "padded":
            data[VA] = np.pad(data[VA], ((0, 1), (0, 0), (0, 0)))
        elif fault == "dtype":
            data[VA] = data[VA].view("<i8")
        elif fault == "reversed":
            data[DV][0] = data[DV][0, ::-1].copy()
            data[CS][0] = data[CS][0, ::-1].copy()
        elif fault == "later":
            data[DV][1:] *= 10
            data[CS][1:] *= 10
        elif fault == "pv_cancel":
            data[PV][:, 1, 4] += [1., -1.]
        emit(cand, plan, data)
        if fault == "ids":
            path = cand/"receipt.json"
            meta = json.loads(path.read_bytes())
            meta["policy_ids"].reverse()
            path.write_text(json.dumps(meta))
        elif fault == "extra":
            (cand/"other.bin").write_bytes(b"extra")
        elif fault == "stale_hash":
            (cand/VA).write_bytes(bytes(data[VA].nbytes))
        result = run(plan, ref, cand)
        row = dict(fault=fault, bump_bp=bump, manifest_sha256=digest(plan.read_bytes()),
                   strict=result["status"], checks=result.get("checks"))
        # Run the actual historical screen, no reimplementation.
        model = {0: "va", 1: "dv01", 25: "dv01_25bp"}[bump]
        proc = subprocess.run([sys.executable, OLD, model, ref, cand], text=True,
                              capture_output=True)
        row.update(legacy_exit=proc.returncode, legacy_last=proc.stdout.splitlines()[-1:])
        if fault in {"unchanged", "death_spike", "reversed", "later", "pv_cancel"}:
            if proc.returncode:
                raise RuntimeError(f"legacy outcome changed: {proc.stdout} {proc.stderr}")
        return row


def test_suite():
    expected = {"unchanged": "PASS"}
    for bump in (0, 1, 25):
        cases = dict(expected)
        if bump:
            cases.update(dict.fromkeys(["reversed", "later", "pv_cancel"], "FAIL"))
        else:
            cases.update(dict.fromkeys("death_spike zero_leak cancel integer".split(), "FAIL"))
            cases.update(dict.fromkeys(
                "nan absent_pair both_short missing padded dtype ids extra stale_hash".split(),
                "INVALID"))
        for fault, status in cases.items():
            row = trial(bump, fault)
            print(json.dumps(row, sort_keys=True))
            if row["strict"] != status:
                raise RuntimeError(row)


if __name__ == "__main__":
    test_suite()
