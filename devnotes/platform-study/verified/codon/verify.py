"""Cross-check one freshly compiled Codon output against lag-2 C++ and shipped plus delta."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from strict.check import compare, require

plan, run = map(Path, sys.argv[1:3])
workers = int(sys.argv[3])
report = json.loads((run/f"report{workers}.json").read_text())
require(report["ok"] and not report["errors"]["flags"] and not report["errors"]["policies"]
        and report["policies"] == 23 and report["workers"] == workers and report["book"] == "shipped"
        and report["model"] == "va" and report["precision"] == "f64" and len(report["runs_s"]) == 7,
        "unexpected Codon receipt")
book = Path("../round2/va-inputs")
shape = tuple(json.loads(Path("contract.json").read_text())["va_shape"])
schema = json.loads((book / "results.json").read_text())
schedule = run / "schedule/va.json"
require(schedule.read_bytes() == (plan/"schedule/va.json").read_bytes(), "schedule drift")
from frozen import reference
refs = [reference(plan)]
require(refs and len({p.read_bytes() for p in refs}) == 1, "missing or conflicting C++ results")
candidate = run / f"out{workers}/va_results.bin"


def load(path):
    require(path.stat().st_size == 8 * np.prod(shape), "bad byte count")
    return np.fromfile(path, "<f8").reshape(shape)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


values = load(candidate)
edited = load(book/"results_shipped.bin")
prem, expense, cash = map(schema["quantities"].index, ("premiums", "expenses", "net_cf"))
for i, months in enumerate(schema["proj_len"]):
    if months > 2:
        delta = 0.01 * edited[i, prem, :months-2]
        edited[i, expense, 2:months] += delta
        edited[i, cash, 2:months] -= delta
    require(not values[i, :, months:].any(), f"padding on row {i}")
require({p.name for p in candidate.parent.iterdir()} == {"discrete_shipped.bin", "va_results.bin"}, "unexpected outputs")
disc = candidate.with_name("discrete_shipped.bin")
other = [p.with_name("discrete_shipped.bin") for p in refs]
require(len({p.read_bytes() for p in other}) == 1, "discrete reference disagreement")
def labels(path):
    require(path.stat().st_size == 23*22*735*8, "wrong discrete shape")
    return np.fromfile(path, "<i8").reshape(23,22,735)

results = dict(discrete=compare(labels(other[0]), labels(disc), exact=True), cpp=compare(load(refs[0]), values), independent=compare(edited, values))
print(json.dumps(dict(workers=workers, checks=results,
                      digest={k:sha(p) for k,p in dict(cpp=refs[0], codon=candidate, discrete=disc,
                                                      schedule=schedule, binary=run/"build/loop_va_f64/loop").items()})))
require(all(r["status"] == "PASS" for r in results.values()), "failed comparison")
