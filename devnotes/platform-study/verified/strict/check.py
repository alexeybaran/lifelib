"""Fail-closed comparison for two independently recorded binary output bundles."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import numpy as np


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(items):
    result = dict(items)
    require(len(items) == len(result), "duplicate JSON key")
    return result


def compare(reference, candidate, exact=False):
    """Check all zero references exactly. Preserve integer precision in diagnostics."""
    r, c = reference, candidate
    require(r.shape == c.shape and r.size, "shape mismatch or empty")
    require(r.dtype == c.dtype and r.dtype.str in ("<f8", "<i8", "|b1"), "wrong dtype")
    require(np.isfinite(r).all() and np.isfinite(c).all(), "non-finite")
    result = {"entries": r.size}
    bad = c != r
    if r.dtype.kind == "f":
        with np.errstate(over="raise"):
            err = np.abs(c - r)
            if not exact:
                bad &= (r == 0) | (err > 1e-6 + 1e-10 * np.abs(r))
            result.update(max_abs=float(err.max()), p95_abs=float(np.percentile(err, 95)))
    result.update(status="FAIL" if bad.any() else "PASS", violations=int(bad.sum()))
    if bad.any():
        i = np.unravel_index(bad.argmax(), r.shape)
        result.update(first=list(map(int, i)), reference=r[i].item(), candidate=c[i].item())
    return result


def validate(plan):
    require(set(plan) == {"revision", "input_sha256", "policy_ids", "bump_bp", "files"},
            "unexpected or missing manifest fields")
    ids = plan["policy_ids"]
    require(isinstance(ids, list) and ids and all(isinstance(i, str) and i for i in ids)
            and len(set(ids)) == len(ids), "invalid policy ids")
    require(re.fullmatch("[0-9a-f]{64}", plan["input_sha256"]), "input hash")
    require(isinstance(plan["revision"], str) and plan["revision"], "revision")
    files = plan["files"]
    require(isinstance(files, dict) and files, "empty comparison set")
    bump = plan["bump_bp"]
    require(type(bump) is int and bump in (0, 1, 25), "unsupported bump")
    risk = {"dv01.bin": [3, 12], "cs01.bin": [3, 12], "liability_pv.bin": [len(ids), 3, 13]}
    if bump:
        for name, shape in risk.items():
            require(files[name]["shape"] == shape and files[name]["dtype"] == "<f8",
                    f"{name}: require closes [-1,11,23], keys 0..11, base -1 first for PV")
    else:
        require(not risk.keys() & files.keys(), "missing bump")
    for name, spec in files.items():
        require(re.fullmatch(r"[a-zA-Z0-9_]+\.bin", name), "unexpected filename")
        require(set(spec) == {"shape", "dtype", "per_policy", "exact"}, name)
        shape = spec["shape"]
        require(isinstance(shape, list) and shape and all(type(i) is int and i > 0 for i in shape),
                f"{name}: shape")
        require(spec["dtype"] in ("<f8", "<i8", "|b1"), f"{name}: dtype")
        require(type(spec["exact"]) is bool and type(spec["per_policy"]) is bool, "flags")
        if spec["per_policy"]:
            require(shape[0] == len(ids), f"{name}: lane count")


def read_bundle(folder, plan, plan_hash):
    names = set(plan["files"])
    require({p.name for p in folder.iterdir()} == names | {"receipt.json"},
            f"{folder}: missing or extra files")
    receipt = json.loads((folder / "receipt.json").read_bytes(), object_pairs_hook=unique)
    require(set(receipt) == {"manifest_sha256", "policy_ids", "files"}
            and receipt["manifest_sha256"] == plan_hash
            and receipt["policy_ids"] == plan["policy_ids"] and receipt["files"].keys() == names,
            f"{folder}: wrong receipt, revision or lane order")
    arrays = {}
    for name, spec in plan["files"].items():
        raw = (folder / name).read_bytes()
        dtype = np.dtype(spec["dtype"])
        require(len(raw) == math.prod(spec["shape"]) * dtype.itemsize, f"{folder/name}: length")
        require(receipt["files"][name] == {"sha256": digest(raw), "dtype": dtype.str,
                                           "shape": spec["shape"]}, f"{folder/name}: metadata")
        if dtype.kind == "b":
            require(max(raw) <= 1, f"{name}: boolean encoding")
        arrays[name] = np.frombuffer(raw, dtype).reshape(spec["shape"])
    return arrays, receipt


def run(manifest, ref, cand):
    try:
        raw = manifest.read_bytes()
        plan = json.loads(raw, object_pairs_hook=unique)
        validate(plan)
        require(not ref.samefile(cand), "same output directory")
        r, rr = read_bundle(ref, plan, digest(raw))
        c, cr = read_bundle(cand, plan, digest(raw))
        checks = {name: compare(r[name], c[name], spec["exact"])
                  for name, spec in plan["files"].items()}
        ok = all(q["status"] == "PASS" for q in checks.values())
        return dict(status="PASS" if ok else "FAIL", checks=checks, bump_bp=plan["bump_bp"],
                    reference=rr, candidate=cr)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError) as e:
        return dict(status="INVALID", reason=str(e))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "ref", "cand"):
        parser.add_argument(key, type=Path)
    result = run(**vars(parser.parse_args()))
    print(json.dumps(result, allow_nan=False))
    sys.exit({"PASS": 0, "FAIL": 1, "INVALID": 2}[result["status"]])
