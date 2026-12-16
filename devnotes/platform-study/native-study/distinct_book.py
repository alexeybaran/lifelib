#!/usr/bin/env python3
"""Expand a pilot book into distinct model points while retaining its product variants."""
import argparse
import json
from pathlib import Path

import numpy as np

from study import MODELS, ROOT, inputs


def make_book(model, count, destination):
    base = inputs(model)
    spec = json.loads((base / "results.json").read_text())
    schema = json.loads((base / "data.json").read_text())
    schedule = ROOT.parent / "gpu-pilot/backends/schedule" / f"{model}.json"
    fields = json.loads(schedule.read_text())["inputs"]["fields"]
    policy_fields = {field["name"] for field in fields if field["role"] == "policy"}
    if model == "va":
        policy_fields.add("sa_pp_init_array")  # The pilot classifies this policy-by-fund matrix as a table.
    supplement = json.loads((ROOT / "fixtures" / f"{model}.json").read_text())
    policies = spec["points"]
    original_rows = np.arange(count) % policies
    (destination / "data").mkdir(parents=True, exist_ok=True)
    for name, metadata in schema.items():
        if metadata["kind"] != "array":
            continue
        dtype = "<f8" if metadata["dtype"] == "float64" else "<i8"
        path = base / "data" / f"{name}.bin"
        target = destination / "data" / path.name
        shape = metadata["shape"]
        if name not in policy_fields:
            target.write_bytes(path.read_bytes())
            continue
        if shape[0] != policies:
            raise ValueError(f"Expected {policies} policy rows in {name}, got {shape[0]}")
        values = np.fromfile(path, dtype=dtype).reshape(shape, order="F")[original_rows]
        if name == "policy_count":
            values *= 0.95 + 0.1 * (np.arange(count) + 1) / (count + 1)
        elif name == "point_id":
            # This identifier is diagnostic in the native scalar models.
            values = np.arange(1, count + 1, dtype=dtype)
        metadata["shape"][0] = count
        values.ravel(order="F").tofile(target)
    for name, values in supplement["numeric"].items():
        supplement["numeric"][name] = [values[i] for i in original_rows]
    metadata = supplement["policy_metadata"]
    supplement["policy_metadata"] = [dict(metadata[row], point_id=str(i+1)) for i, row in enumerate(original_rows)]
    spec.update(points=count, timing_policies=count, proj_len=[spec["proj_len"][i] for i in original_rows])
    for name, document in [("results", spec), ("data", schema), ("supplement", supplement)]:
        (destination / f"{name}.json").write_text(json.dumps(document) + "\n")
    (destination / "refs.json").write_bytes((base / "refs.json").read_bytes())
    return destination / "supplement.json"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("policies", type=int)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.policies < 1:
        parser.error("policies must be positive")
    print(make_book(args.model, args.policies, args.output))
