#!/usr/bin/env python3
"""Check PoC 6 Python-to-C++ VA transformations against original recursive formulas.

Run from the root of alexeybaran/lifelib at b0413dff with Python 3.12,
NumPy, bash and g++ with OpenMP. Everything builds in temporary storage.
An exit code of 1 after the JSON report means the comparisons found wrong values.
The live modelx front end and any production admission gate are out of scope.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

import numpy as np

PIN = "b0413dffbcc49b0dcb2620246971529184e1a861"
BLOBS = {
    "round2/va-inputs/formulas.json": "6d78ed584947d07ed19ab37b39f8c278f16ad216",
    "round2/va-inputs/refs.json": "7a7cc9854eccd9d78d0126b0f26e13dd1fca00d6",
    "round2/va-inputs/types.json": "275736fa5ac9c24c1a3d85d0c7038961045c4623",
    "platform-choice/p/normalize.py": "740ce449a4206f5526a6253476e136f99925f37c",
    "platform-choice/p/run.py": "812cfd8a5e0de3892ceb0756a1451b4395bfe7a8",
    "verified/oracle.py": "3d83946ea862d36b6f95b7419f37b14c4d57a173",
    "authoring-trial/lower.py": "d353b992f0d58e14404ed8c652f758ee0ff5383a",
    "end-to-end-trial/py/compiler.py": "99fd25f74e17430959641a36d20e16d9d7463a35",
    "end-to-end-trial/py/models.py": "8cb0ac5751dcc684df770fa630e92593f5fae268"
}
STUDY = Path.cwd() / "devnotes/platform-study"
sys.dont_write_bytecode = True
sys.path[:0] = [str(STUDY / "end-to-end-trial/py"), str(STUDY / "platform-choice/p")]
from compiler import annual_split, e, lower, revision, save, strict_types
from normalize import normalize
from oracle import Model
from regression import errors


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def model(case):
    cells, _ = revision("current" if case == "current" else "base")
    if case == "guard":
        cells["expenses"] += " + activity_fee(t)"
        cells["activity_fee"] = """def activity_fee(t: int) -> float:
    if not is_anniv(t) or policy_year(t) == 1:
        return 1.0 if is_wd_year(t) else 0.0
    return 0.0"""
    else:
        cells["expenses"] += " + (1.0 if is_wd_year(t) else 0.0)"
    return cells


def changed_book(book, dest):
    shutil.copytree(book, dest)
    path = dest / "data/wd_amount_array.bin"
    value = np.fromfile(path, "<f8").reshape((3, -1), order="F")
    require(value[1, 8] == 0, "Withdrawal fixture changed")
    value[1, 8] = 100.0
    value.ravel(order="F").tofile(path)
    return dest


def audit(case, stage, truth, book, inputs, schema, binary, digest, outfile, dest):
    dest.mkdir()
    status = json.loads(e.run(stage, binary, "loop-run", "shipped", "1", dest,
                              PILOT_DATA=str(inputs), PILOT_REPS="1"))
    require(e.digest(binary) == digest, "Changed executable")
    require(status["ok"] and not status["errors"]["flags"] and
            status["precision"] == "f64", "Worker refused or flagged input")
    ids = np.fromfile(inputs / "data/point_id.bin", "<i8")
    require(np.array_equal(ids, np.fromfile(dest / "policy.bin", "<i8")), "ID mismatch")
    raw = Model(truth, inputs, False)
    expected = raw.project(schema, [])[0]
    names = schema["quantities"]
    shape = (len(ids), len(names) + len(lower.EXTRA), schema["T"])
    actual = np.fromfile(dest / outfile, "<f8").reshape(shape)[:, :len(names)]
    bad = errors(expected, actual)
    result = dict(worker_ok=status["ok"], flags=status["errors"]["flags"],
                  mismatches=int(bad.sum()), ids=ids[bad.any(axis=(1, 2))].tolist(),
                  by_field={n: int(k) for n, k in zip(names, bad.sum(axis=(0, 2))) if k})
    # Check every fee against a separate cash-flow ledger. The base model keeps
    # the exact same predicate as the edit, removing only the additional fee.
    base = truth.parent / "without_fee"
    base_model = Model(base, inputs, False)
    plain = base_model.project(schema, [])[0]
    fees = np.zeros((len(ids), schema["T"]))
    for i, length in enumerate(schema["proj_len"]):
        ns = base_model.policy(i)
        for t in range(length):
            if not ns["is_active"](t):
                continue
            if case == "guard" and ns["is_anniv"](t) and ns["policy_year"](t) != 1:
                continue
            fees[i, t] = float(ns["is_wd_taken"](t) if case == "current" else ns["is_wd_year"](t))
        ns.clear()
    plain[:, names.index("expenses")] += fees
    plain[:, names.index("net_cf")] -= fees
    require(not errors(expected, plain).any(), "Independent fee ledger disagrees with source")
    result["ledger_agrees"] = True
    if bad.any():
        i, j, t = map(int, np.argwhere(bad)[0])
        result["first"] = dict(id=int(ids[i]), field=names[j], month=t,
                               expected=float(expected[i, j, t]), observed=float(actual[i, j, t]))
    if case == "guard" and inputs != book:
        i = int(np.flatnonzero(ids == 4)[0])
        ns = raw.policy(i)
        result["policy_4_first_year_withdrawals"] = [t for t in range(12) if ns["is_wd_taken"](t)]
        result["policy_4_expense_mismatch_months"] = np.flatnonzero(bad[i, names.index("expenses")]).tolist()
    return result


def probe(case, release):
    with tempfile.TemporaryDirectory(prefix="p6-va-") as work:
        home = Path(work)
        stage = home / "build"
        stage.mkdir()
        cfg, book, schema = e.stage(stage, "va", "base")
        cells = model(case)
        truth = home / "original"
        for path, defs in ((truth, cells), (home / "without_fee", revision(
                "current" if case == "current" else "base")[0])):
            path.mkdir()
            source = e.read(stage / "formulas.json")
            source["Projection"].update(defs)
            save(path / "formulas.json", source)
            shutil.copy(stage / "refs.json", path / "refs.json")
        # Enter at the same seven VA roots and new helper boundary as p/run.py.
        require(set(cells) >= lower.ROOTS, "Incomplete VA roots")
        normalized = normalize(cells)
        lower.prepare(stage, annual_split(normalized))
        strict_types(stage)
        if release:
            e.RULES["compiler_flags"] = "-ffp-contract=off"
        e.build(stage, "va")
        binary = stage / "cpp/build/va/f64/bin/pilot"
        digest = e.digest(binary)
        consumer = "activity_fee" if case == "guard" else "expenses"
        record = dict(case=case, binary_sha256=digest, compiler_flags=e.RULES["compiler_flags"],
                      predicate=cells["is_wd_year"], consumer=cells[consumer],
                      normalized=normalized[consumer], books={})
        for name, inputs in (("shipped", book), ("alternate", changed_book(book, home / "second"))):
            record["books"][name] = audit(case, stage, truth, book, inputs, schema, binary, digest,
                                          cfg["checker"]["shipped_out"], home / name)
        return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--release", action="store_true", help="Use the PoC 6 release flags")
    parser.add_argument("--allow-changes", action="store_true", help="Test a patched checkout")
    args = parser.parse_args()
    changed = []
    for name, sha in BLOBS.items():
        data = (STUDY / name).read_bytes()
        if hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() != sha:
            changed.append(name)
    require(not changed or args.allow_changes, f"Unexpected changes to {changed}. See --allow-changes.")
    cases = [probe(c, args.release) for c in ("control", "guard", "current")]
    print(json.dumps(dict(reference_commit=PIN, changed_files=changed, cases=cases), indent=2))
    return int(any(b["mismatches"] for c in cases for b in c["books"].values()))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(2)
