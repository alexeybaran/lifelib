"""Resolve a checked VA result by its receipt, even after moving its run folder."""
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference(revision):
    receipt = json.loads((revision.parents[1]/"va-lag2.json").read_text())
    if receipt["schedule_sha256"] != digest(revision/"schedule/va.json"):
        raise ValueError("stale schedule")
    rows = [r for r in receipt["runs"] if r["workers"] == 1 and r["book"] == "shipped"]
    row, = rows
    folder = revision/Path(row["out"]).name
    if set(row["hashes"]) != {"va_results.bin","discrete_shipped.bin"}:
        raise ValueError("missing comparison")
    for name,value in row["hashes"].items():
        if digest(folder/name) != value:
            raise ValueError("stale result")
    return folder/"va_results.bin"
