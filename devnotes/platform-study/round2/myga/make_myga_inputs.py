"""Pilot, task M (coordinator; PILOT-MYGA-TASK.md): neutral inputs and LIVE-modelx references for the standalone
MYGA_US_SEC model, in the formats of the unseen-model task (adapted from unseen/make_unseen_inputs.py).

Step 1 (live modelx, about 20 s):  cd <lifelib>/lifelib/libraries/uslib/products/fixed_deferred_annuity &&
    PYTHONPATH=<lifelib> /root/.venv-alm/bin/python <round2>/sec/dump_model.py DUMP $PWD/MYGA_US_SEC
Step 2 (this script):  PYTHONPATH=<lifelib> python make_myga_inputs.py DUMP OUT_DIR
Writes OUT_DIR: formulas.json, refs.json, data.json, data/*.bin, types.json (copied or filtered from DUMP),
results_shipped.bin, expected_timing.bin, results.json, cells_Projection.bin, cells.json. README.md is written by hand."""
import ast, json, os, shutil, sys
import numpy as np
from pathlib import Path
DUMP, OUT = sys.argv[1], sys.argv[2]
MODEL = Path(__file__).resolve().parents[4] / "lifelib/libraries/uslib/products/fixed_deferred_annuity/MYGA_US_SEC"
# (quantity name, Cell, Reference names of the arguments after t)
RESULTS = [("pols_if", "pols_if", []), ("premiums", "premiums", []), ("withdrawals", "withdrawals", []),
           ("claims_death", "claims", ["DEATH"]), ("claims_lapse", "claims", ["LAPSE"]),
           ("claims_annuitization", "claims", ["ANNUITIZATION"]), ("claims_maturity", "claims", ["MATURITY"]),
           ("commissions", "commissions", []), ("expenses", "expenses", []), ("premium_taxes", "premium_taxes", []),
           ("net_cf", "net_cf", []), ("av_pp", "av_pp", []), ("mgsv_pp", "mgsv_pp", []),
           ("mva_pp", "mva_pp", []), ("surr_value_pp", "surr_value_pp", []), ("pols_lapse", "pols_lapse", [])]
TIMING_POLICIES = 11200         # policy n of the timing book is shipped point n mod 14 (see MYGA-TASK-NOTES.md)
DEBUG_POINTS = (4,)
os.makedirs(OUT + "/data", exist_ok=True)
for f in ("refs.json", "data.json"): shutil.copy(f"{DUMP}/{f}", OUT)
for f in os.listdir(f"{DUMP}/data"): shutil.copy(f"{DUMP}/data/{f}", f"{OUT}/data/{f}")
types = json.load(open(f"{DUMP}/types.json"))
# formulas: the Cells the live run evaluated, plus every Cell a kept source names (closure)
src_all = open(MODEL / "Projection/__init__.py").read()
tree = ast.parse(src_all); lines = src_all.splitlines(keepends=True)
src = {n.name: "".join(lines[(n.decorator_list[0].lineno if n.decorator_list else n.lineno) - 1: n.end_lineno]) for n in tree.body if isinstance(n, ast.FunctionDef)}
keep = {c for c, t in types["types"].items() if t}; todo = list(keep)
while todo:
    n = todo.pop()
    for node in ast.walk(ast.parse(src[n])):
        if isinstance(node, ast.Name) and node.id in src and node.id not in keep: keep.add(node.id); todo.append(node.id)
assert all(c in keep for _, c, _ in RESULTS)
formulas = {"Projection": {n: src[n] for n in src if n in keep}, "_params": {"Projection": ["idx"]}}
json.dump(formulas, open(OUT + "/formulas.json", "w"), indent=1)
types["types"] = {k: v for k, v in types["types"].items() if k in keep}
types["argkinds"] = {k: v for k, v in types["argkinds"].items() if k in keep}
json.dump(types, open(OUT + "/types.json", "w"), indent=1)
# data.json: only what kept formulas read
used = {n.attr for s in formulas["Projection"].values() for n in ast.walk(ast.parse(s)) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data"}
meta = json.load(open(OUT + "/data.json"))
for k in list(meta):
    if k not in used:
        meta.pop(k)
        if os.path.exists(f"{OUT}/data/{k}.bin"): os.remove(f"{OUT}/data/{k}.bin")
assert all(v["kind"] != "skipped" for v in meta.values()), meta
json.dump(meta, open(OUT + "/data.json", "w"), indent=1)
# refs.json: only what kept formulas read by bare name
refs = json.load(open(OUT + "/refs.json"))
names = {n.id for s in formulas["Projection"].values() for n in ast.walk(ast.parse(s)) if isinstance(n, ast.Name)}
refs["refs"] = {k: v for k, v in refs["refs"].items() if k in names or any(k in a for _, _, a in RESULTS)}
json.dump(refs, open(OUT + "/refs.json", "w"), indent=1)
# results per shipped point
npts = types["n_points"]
pl = np.fromfile(f"{DUMP}/ref/proj_len.bin").reshape(-1, 5); proj_len = {int(r[0]): int(r[4]) for r in pl}
T = max(proj_len.values())
refval = {k: v["value"] for k, v in refs["refs"].items()}
res = np.zeros((npts, len(RESULTS), T))
for q, (name, c, args) in enumerate(RESULTS):
    r = np.fromfile(f"{DUMP}/ref/{c}.bin").reshape(-1, 5)
    for j, a in enumerate(args): r = r[r[:, 2 + j] == refval[a]]
    for p in range(npts):
        rr = r[(r[:, 0] == p) & (r[:, 1] >= 0) & (r[:, 1] < proj_len[p])]
        t = rr[:, 1].astype(int)
        assert sorted(t.tolist()) == list(range(proj_len[p])), (name, p, len(t), proj_len[p])
        res[p, q, t] = rr[:, 4]
res.tofile(OUT + "/results_shipped.bin")
# timing book: sums over policies n = 0..N-1 (point n mod 14) in index order, one accumulator per (quantity, month)
tot = np.zeros((len(RESULTS), T))
for n in range(TIMING_POLICIES):
    tot += res[n % npts]           # elementwise: each (q, t) accumulator receives one term per policy, in index order
tot.tofile(OUT + "/expected_timing.bin")
json.dump(dict(model="MYGA_US_SEC (lifelib fork, branch claude/lifelib-asset-alm-library-s3l80l)", provenance="live modelx (sec/dump_model.py), myga/make_myga_inputs.py",
               points=npts, proj_len=[proj_len[p] for p in range(npts)], T=T, quantities=[q for q, _, _ in RESULTS],
               calls={q: [c] + a for q, c, a in RESULTS}, timing_policies=TIMING_POLICIES,
               shipped_layout=f"float64 [points, quantities, T] row-major; zero where t >= proj_len(point)",
               timing_layout=f"float64 [quantities, T] row-major: sum over policies n = 0..N-1 (shipped point n mod {npts}), in index order",
               totals_shipped={q: float(res[:, k, :].sum()) for k, (q, _, _) in enumerate(RESULTS)}), open(OUT + "/results.json", "w"), indent=1)
# debugging rows: every cached scalar value of the debugging point(s)
ref = json.load(open(f"{DUMP}/ref.json")); names = sorted(c for c in ref if c in keep); rows = []
for cid, c in enumerate(names):
    r = np.fromfile(f"{DUMP}/ref/{c}.bin").reshape(-1, 5); r = r[np.isin(r[:, 0], DEBUG_POINTS)]
    if len(r): rows.append(np.column_stack([np.full(len(r), float(cid)), r]))
a = np.vstack(rows); a.tofile(OUT + "/cells_Projection.bin")
json.dump(dict(cells=names, nargs={c: ref[c]["nargs"] for c in names}, rows=int(len(a)), points=list(DEBUG_POINTS),
               layout="float64 rows [cell id, point index, arg1, arg2, arg3, value]; unused argument slots 0.0"), open(OUT + "/cells.json", "w"), indent=1)
print("kept", len(keep), "cells; T", T, "; debug rows", len(a), "; data", len(meta), "; refs", len(refs["refs"]))
