"""Pilot, task V (coordinator; PILOT-VA-TASK.md): neutral inputs and LIVE-modelx references for VA_US_SEC, in the
formats of the unseen-model task (adapted from myga/make_myga_inputs.py, itself from unseen/make_unseen_inputs.py).

Step 1 (live modelx, about 45 s):  cd <lifelib>/lifelib/libraries/uslib/products/variable_annuity &&
    PYTHONPATH=<lifelib> /root/.venv-alm/bin/python <round2>/sec/dump_model.py DUMP $PWD/VA_US_SEC
Step 2 (this script):  PYTHONPATH=<lifelib> /root/.venv-alm/bin/python make_va_inputs.py DUMP OUT_DIR
Writes OUT_DIR: formulas.json, refs.json, data.json, data/*.bin, types.json (copied or filtered from DUMP),
results_shipped.bin, expected_timing.bin, results.json, cells_Projection.bin, cells.json. README.md is written by hand.
Differences from task M: `calls` arguments may be int literals (`sa_pp(t, 1)`); data.json marks each item's
`access` ("call": `data.NAME()`, "attribute": `data.NAME`, a Data Reference read bare)."""
import ast, json, os, shutil, sys
import numpy as np
from pathlib import Path
DUMP, OUT = sys.argv[1], sys.argv[2]
MODEL = Path(__file__).resolve().parents[4] / "lifelib/libraries/uslib/products/variable_annuity/VA_US_SEC"
# (quantity name, Cell, arguments after t: Reference names or int literals)
RESULTS = [("pols_if", "pols_if", []), ("pols_lapse", "pols_lapse", []), ("premiums", "premiums", []),
           ("asset_charges", "asset_charges", []), ("fees_glwb", "fees_glwb", []), ("fees_gmdb", "fees_gmdb", []),
           ("maint_fees", "maint_fees", []), ("withdrawals", "withdrawals", []), ("glwb_payments", "glwb_payments", []),
           ("claims_death", "claims", ["DEATH"]), ("claims_lapse", "claims", ["LAPSE"]),
           ("surr_benefit_pp", "surr_benefit_pp", []), ("expenses", "expenses", []), ("net_cf", "net_cf", []),
           ("av_pp", "av_pp", []), ("sa_pp_1", "sa_pp", [1]), ("fund_expense_pp", "fund_expense_pp", []),
           ("gwb_pp", "gwb_pp", []), ("gawa_pp", "gawa_pp", []), ("db_pp", "db_pp", [])]
TIMING_POLICIES = int(os.environ.get("VA_TIMING_POLICIES", "6647"))   # 289 x 23; policy n = shipped point n mod 23 (VA-TASK-NOTES.md)
DEBUG_POINTS = (16,)            # VA-000006-M41: in force, VIX fee reset, CMT-linked roll-up, two subaccounts
os.makedirs(OUT + "/data", exist_ok=True)
for f in ("refs.json", "data.json"): shutil.copy(f"{DUMP}/{f}", OUT)
for f in os.listdir(f"{DUMP}/data"): shutil.copy(f"{DUMP}/data/{f}", f"{OUT}/data/{f}")
types = json.load(open(f"{DUMP}/types.json"))
# formulas: the Cells the live run evaluated, plus every Cell a kept source names (closure); reports and checks out
src_all = open(MODEL / "Projection/__init__.py").read()
tree = ast.parse(src_all); lines = src_all.splitlines(keepends=True)
src = {n.name: "".join(lines[(n.decorator_list[0].lineno if n.decorator_list else n.lineno) - 1: n.end_lineno]) for n in tree.body if isinstance(n, ast.FunctionDef)}
DROP = {c for c in src if c.startswith(("result_", "check_"))}
keep = {c for c, t in types["types"].items() if t and c not in DROP}; todo = list(keep)
while todo:
    n = todo.pop()
    for node in ast.walk(ast.parse(src[n])):
        if isinstance(node, ast.Name) and node.id in src and node.id not in keep and node.id not in DROP: keep.add(node.id); todo.append(node.id)
assert all(c in keep for _, c, _ in RESULTS)
formulas = {"Projection": {n: src[n] for n in src if n in keep}, "_params": {"Projection": ["idx"]}}
json.dump(formulas, open(OUT + "/formulas.json", "w"), indent=1)
types["types"] = {k: v for k, v in types["types"].items() if k in keep}
types["argkinds"] = {k: v for k, v in types["argkinds"].items() if k in keep}
json.dump(types, open(OUT + "/types.json", "w"), indent=1)
# data.json: only what kept formulas read, with how they read it
called, bare = set(), set()
for s in formulas["Projection"].values():
    t_ = ast.parse(s)
    funcs = {id(n.func) for n in ast.walk(t_) if isinstance(n, ast.Call)}
    for n in ast.walk(t_):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data":
            (called if id(n) in funcs else bare).add(n.attr)
assert not (called & bare), called & bare
meta = json.load(open(OUT + "/data.json"))
for k in list(meta):
    if k not in called | bare:
        meta.pop(k)
        if os.path.exists(f"{OUT}/data/{k}.bin"): os.remove(f"{OUT}/data/{k}.bin")
    else:
        meta[k]["access"] = "call" if k in called else "attribute"
assert set(meta) == called | bare, (called | bare) - set(meta)
assert all(v["kind"] != "skipped" for v in meta.values()), meta
json.dump(meta, open(OUT + "/data.json", "w"), indent=1)
# refs.json: only what kept formulas read by bare name
refs = json.load(open(OUT + "/refs.json"))
names = {n.id for s in formulas["Projection"].values() for n in ast.walk(ast.parse(s)) if isinstance(n, ast.Name)}
refs["refs"] = {k: v for k, v in refs["refs"].items() if k in names or any(k in a for _, _, a in RESULTS)}
used_codes = {v["value"] for v in refs["refs"].values() if v["kind"] == "str"}
refs["strings"] = {s: c for s, c in refs["strings"].items() if c in used_codes}
json.dump(refs, open(OUT + "/refs.json", "w"), indent=1)
# results per shipped point
npts = types["n_points"]
pl = np.fromfile(f"{DUMP}/ref/proj_len.bin").reshape(-1, 5); proj_len = {int(r[0]): int(r[4]) for r in pl}
T = max(proj_len.values())
refval = {k: v["value"] for k, v in refs["refs"].items()}
res = np.zeros((npts, len(RESULTS), T))
for q, (name, c, args) in enumerate(RESULTS):
    r = np.fromfile(f"{DUMP}/ref/{c}.bin").reshape(-1, 5)
    for j, a in enumerate(args): r = r[r[:, 2 + j] == (a if isinstance(a, int) else refval[a])]
    for p in range(npts):
        rr = r[(r[:, 0] == p) & (r[:, 1] >= 0) & (r[:, 1] < proj_len[p])]
        t = rr[:, 1].astype(int)
        assert sorted(t.tolist()) == list(range(proj_len[p])), (name, p, len(t), proj_len[p])
        res[p, q, t] = rr[:, 4]
res.tofile(OUT + "/results_shipped.bin")
# timing book: sums over policies n = 0..N-1 (point n mod 23) in index order, one accumulator per (quantity, month)
tot = np.zeros((len(RESULTS), T))
for n in range(TIMING_POLICIES):
    tot += res[n % npts]           # elementwise: each (q, t) accumulator receives one term per policy, in index order
tot.tofile(OUT + "/expected_timing.bin")
json.dump(dict(model="VA_US_SEC (lifelib fork, branch claude/lifelib-asset-alm-library-s3l80l)", provenance="live modelx (sec/dump_model.py), va/make_va_inputs.py",
               points=npts, proj_len=[proj_len[p] for p in range(npts)], T=T, quantities=[q for q, _, _ in RESULTS],
               calls={q: [c] + a for q, c, a in RESULTS}, timing_policies=TIMING_POLICIES,
               shipped_layout="float64 [points, quantities, T] row-major; zero where t >= proj_len(point)",
               timing_layout=f"float64 [quantities, T] row-major: sum over policies n = 0..N-1 (shipped point n mod {npts}), in index order",
               totals_shipped={q: float(res[:, k, :].sum()) for k, (q, _, _) in enumerate(RESULTS)}), open(OUT + "/results.json", "w"), indent=1)
# debugging rows: every cached scalar value of the debugging point(s) (Cells keyed by a float are not dumped)
ref = json.load(open(f"{DUMP}/ref.json")); names = sorted(c for c in ref if c in keep); rows = []
for cid, c in enumerate(names):
    r = np.fromfile(f"{DUMP}/ref/{c}.bin").reshape(-1, 5); r = r[np.isin(r[:, 0], DEBUG_POINTS)]
    if len(r): rows.append(np.column_stack([np.full(len(r), float(cid)), r]))
a = np.vstack(rows); a.tofile(OUT + "/cells_Projection.bin")
json.dump(dict(cells=names, nargs={c: ref[c]["nargs"] for c in names}, rows=int(len(a)), points=list(DEBUG_POINTS),
               layout="float64 rows [cell id, point index, arg1, arg2, arg3, value]; unused argument slots 0.0"), open(OUT + "/cells.json", "w"), indent=1)
print("kept", len(keep), "cells; T", T, "; debug rows", len(a), "; data", len(meta), "(attribute:", sorted(bare), "); refs", len(refs["refs"]),
      "; strings", refs["strings"])
