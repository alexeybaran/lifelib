"""Round 2: write the inputs and the reference results of the Milestone II asset step (experiment W6, simple
policy: fixed proportions at decisions, pro-rata funding of shortfalls; contract (b)) in neutral files, so the
step can be ported to another platform and checked bit for bit.

The reference is the project's own plain-Python run, devnotes/alm/m2/w6ref.py (run(refs, tb, b)); the inputs are
what it reads: the dict `refs` and the path's per-unit value and receipt tables (the kernel's PathTab, read here
through its accessors t_pv, t_pvc, t_pvd, t_lv, t_R for every row and month).

  meta.json            scalars of refs, array names/dtypes/shapes, T, the reference's seconds
  refs/NAME.bin        every array of refs that w6ref.run reads (float64 / int64 / uint8)
  tab_pv.bin, tab_pvc.bin, tab_pvd.bin   float64 [NROW, T+1], row-major: value per unit of global row g at month t = -1..T-1
                       (column t+1); NaN where the row is not yet issued (pool rows before their decision month)
  tab_lv.bin, tab_R.bin                  float64 [NLEG, T+1]: leg value and receipt per unit, by global leg entry e
  ref_months.bin       float64 [NB, T, NQ]: for each trial amount b, month and quantity (names in meta.json)
  ref_units.bin        float64 [NB, NINST]: units of every instrument after the last month; ref_inst.bin int64 [NINST, 3] (book,row,grow) for trial 0
Usage: /root/.venv-alm/bin/python dump_w6.py N OUT_DIR [compact]      (N = 100 or 5000 instruments in the opening book)
With `compact` (the form kept in pilot-inputs/asset): the tables hold only the rows a run can read, i.e. the opening
rows and every candidate row bought in any of 51 runs with opening amounts from 0.80 to 1.30 x the base amount;
rowmap.bin (int64[NROW]) and legmap.bin (int64[NLEG]) give each global row's / leg entry's position in the compact
tables, or -1 (a run that reads such a row is outside the pack's range).
"""
import json, os, sys, time
sys.path.insert(0, "/home/user/lifelib/devnotes/alm/experiments/m2/w6")
import numpy as np
import nenv  # noqa: F401  (the W6 environment: read-only use of the project's code and its native build)
import ref, w6alm, w6ref
from nkern import kbook as kb

n = int(sys.argv[1]); OUT = sys.argv[2]; os.makedirs(OUT + "/refs", exist_ok=True); T = 600
path, spec, S, mis, info = ref.setup(n)
refs, tb = w6alm.path_arrays(path, spec, S)
w6alm.fill(tb, 1)
NONE = 1 << 30      # the model's "no netting set / no candidate" code in int arrays (w6alm.NONE); the plain reference and this dump use -1
changed = []
for k, v in list(refs.items()):
    if isinstance(v, np.ndarray) and v.dtype.kind == "i" and (v == NONE).any():
        refs[k] = np.where(v == NONE, -1, v); changed.append(k)
print("arrays where the code NONE (1<<30) was written as -1:", changed)
USED = "C NS REP G nopen fxf acc pay isdec dec date csa_ccy csa_rate gcls ghs glp gcash gdc gnet gpk_lo ge_ratio ge_ccy ge_der roff cand cand_lo dmon wopen fx_cost DPM tol min_cash operating_cash sweep_on ratio liab0 cash0".split()
meta = dict(n=n, T=T, scalars={}, arrays={})
for k in USED:
    v = refs[k]
    if isinstance(v, np.ndarray) or isinstance(v, (list, tuple)):
        a = np.asarray(v); a = a.astype({"f": "float64", "i": "int64", "u": "int64", "b": "uint8"}[a.dtype.kind])
        a.tofile(f"{OUT}/refs/{k}.bin"); meta["arrays"][k] = dict(dtype=str(a.dtype), shape=list(a.shape))
    else:
        meta["scalars"][k] = v.item() if isinstance(v, np.generic) else v
roff = [int(x) for x in refs["roff"]]; gpk = [int(x) for x in refs["gpk_lo"]]; dmon = [int(x) for x in refs["dmon"]]
NROW = roff[-1]; NLEG = gpk[NROW]
pv = np.full((NROW, T + 1), np.nan); pvc = pv.copy(); pvd = pv.copy(); lv = np.full((NLEG, T + 1), np.nan); R = lv.copy()
t0 = time.perf_counter()
for b in range(len(roff) - 1):
    first = -1 if b == 0 else dmon[b - 1]
    for row in range(roff[b + 1] - roff[b]):
        g = roff[b] + row
        for t in range(first, T):
            if t >= 0 or b == 0:
                pv[g, t + 1] = kb.t_pv(tb, b, row, t); pvd[g, t + 1] = kb.t_pvd(tb, b, row, t)
            if t >= 0:
                pvc[g, t + 1] = kb.t_pvc(tb, b, row, t)
                for e in range(gpk[g + 1] - gpk[g]):
                    lv[gpk[g] + e, t + 1] = kb.t_lv(tb, b, row, e, t); R[gpk[g] + e, t + 1] = kb.t_R(tb, b, row, e, t)
compact = len(sys.argv) > 3 and sys.argv[3] == "compact"
if compact:
    b0_ = refs["ratio"] * refs["liab0"]; used = set(range(int(refs["nopen"])))
    for k in range(51):
        o = w6ref.run(refs, tb, (0.80 + 0.01 * k) * b0_); used |= set(o["inst"]["grow"])
    keep = np.array(sorted(used), dtype="int64"); rowmap = np.full(NROW, -1, dtype="int64"); rowmap[keep] = np.arange(len(keep))
    legs = np.array([e for g in keep for e in range(gpk[g], gpk[g + 1])], dtype="int64"); legmap = np.full(NLEG, -1, dtype="int64"); legmap[legs] = np.arange(len(legs))
    rowmap.tofile(f"{OUT}/rowmap.bin"); legmap.tofile(f"{OUT}/legmap.bin")
    pv, pvc, pvd, lv, R = pv[keep], pvc[keep], pvd[keep], lv[legs], R[legs]
    meta["compact"] = dict(rows_kept=int(len(keep)), legs_kept=int(len(legs)), amounts="0.80..1.30 x base in steps of 0.01")
for name, a in (("pv", pv), ("pvc", pvc), ("pvd", pvd), ("lv", lv), ("R", R)): a.tofile(f"{OUT}/tab_{name}.bin")
meta["tables"] = dict(NROW=NROW, NLEG=NLEG, seconds_to_read=time.perf_counter() - t0)
# reference runs: the base amount (b = 0: ratio x liabilities) and four other trial amounts, as a funding solve would ask
b0 = refs["ratio"] * refs["liab0"]; trials = [0.0, 0.9 * b0, 0.95 * b0, 1.05 * b0, 1.1 * b0]
Q = ["kind", "vsum_pre", "liq", "value_pre", "floor", "need", "fs", "cost", "mv", "cash_rep", "value", "n_held"]
QV = [("receipts", "C"), ("cash_pre", "C"), ("tc", "C"), ("cash", "C"), ("sweep", "C"), ("mtm_pre", "NS"), ("coll_pre", "NS"), ("mtm_post", "NS"), ("coll", "NS")]
C, NS = int(refs["C"]), int(refs["NS"]); names = Q + [f"{q}[{i}]" for q, d in QV for i in range(C if d == "C" else NS)]
months = np.zeros((len(trials), T, len(names))); secs = []; units = []; insts = None
for ib, b in enumerate(trials):
    t0 = time.perf_counter(); out = w6ref.run(refs, tb, b); secs.append(time.perf_counter() - t0)
    for m in out["months"]:
        row = [float(m[q]) if q != "n_held" else float(len(m["held"])) for q in Q]
        for q, d in QV: row += [float(x) for x in m[q]]
        months[ib, m["t"]] = row
    u = np.zeros(len(out["inst"]["book"])); last = out["months"][-1]
    for i, x in zip(last["held"], last["units"]): u[i] = x
    units.append(u)
    if ib == 0: insts = np.array([out["inst"]["book"], out["inst"]["prow"], out["inst"]["grow"]], dtype="int64").T
    print(f"reference run b={b!r}: {secs[-1]:.2f} s; value(599) {out['months'][-1]['value']!r}; instruments {len(u)}; funding months {sum(1 for x in out['months'] if x['kind'] == 2)}")
months.tofile(f"{OUT}/ref_months.bin"); insts.tofile(f"{OUT}/ref_inst.bin")
NI = max(len(u) for u in units); U = np.zeros((len(trials), NI))
for ib, u in enumerate(units): U[ib, :len(u)] = u
U.tofile(f"{OUT}/ref_units.bin")
meta["reference"] = dict(trials=trials, trials_hex=[float(x).hex() for x in trials], quantities=names, python_seconds=secs, n_inst=[len(u) for u in units], NINST=NI)
json.dump(meta, open(OUT + "/meta.json", "w"), indent=1)
print("rows", NROW, "legs", NLEG, "table read s", round(meta["tables"]["seconds_to_read"], 1), "scalars", meta["scalars"])
