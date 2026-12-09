"""Pilot (reduced scope, reduce.py): run the live DV01 model (modelx; lifelib/libraries/uslib/products/fixed_deferred_annuity/dv01_sec)
on the shipped book of 14 policies, ESG path 1, closes -1, 11 and 23, base curve and 12 key-rate curves, and write
in neutral files everything a port to another platform needs and everything it can be checked against:

  formulas/SPACE.py           the source of every Cell of Actual, Valuation and Market, as modelx holds it
  refs.json                   scalar References of Actual/Valuation (strings numbered)
  data.json, data/NAME.bin    every Data value the formulas read (float64/int64/uint8, column-major)
  esg_P.bin                   ESG.P_t_T_path(i, j, 1) for i = 0..IMAX, j = 0..JMAX (float64 [IMAX+1, JMAX+1], column-major; NaN where j < i)
  types.json                  per Space: the Python types each Cell returned, argument kinds and ranges seen
  ref/SPACE__CELL.bin         cached scalar values of selected items: rows of float64 [item key (4, padded with -9), arg1, arg2, value]
  ref.json                    row counts and key layout
  report.json                 the report: dv01 and cs01 (3 x 12, as hex and as floats), per-item liability_pv (hex),
                              base cash flows per close, totals, and the seconds live modelx took
Usage: /root/.venv-alm/bin/python dump_dv01.py OUT_DIR
"""
import ast, json, os, sys, time
import numpy as np
sys.setrecursionlimit(100000)
import threading; threading.stack_size(268_435_455)
OUT = sys.argv[1]
for d in ("data", "ref", "formulas"): os.makedirs(f"{OUT}/{d}", exist_ok=True)

def main():
    from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import build_model, report
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from reduce import reduce
    t0 = time.perf_counter(); model = build_model(); reduce(model); build_s = time.perf_counter() - t0
    A, V, M, D, ESG, O = model.Actual, model.Valuation, model.Market, model.Data, model.ESG, model.Outer
    keys = list(range(len(D.shock_key_months()))); months = (-1, 11, 23); ids = list(V.point_indices()); S = 1
    # ---- formulas
    srcs = {}
    for sp in (A, V, M):
        srcs[sp.name] = {n: c.formula.source for n, c in sp.cells.items()}
        open(f"{OUT}/formulas/{sp.name}.py", "w").write("\n\n".join(srcs[sp.name][n] for n in srcs[sp.name]) + "\n")
    # ---- run: the report's values; each Valuation item is harvested (types, ranges, reference rows) and released
    types, argk, rng, refmeta, rowsall = {}, {}, {}, {}, {}
    strings = {}
    def code(s): return strings.setdefault(s, len(strings) + 1)
    full = {(m, k) for m, k in ((-1, -1), (11, -1), (23, -1), (11, 4), (23, 11), (-1, 0))}
    def harvest(sp, key, item, keylen, keep):
        name = sp.name
        if name not in types:
            types[name] = {c: set() for c in sp.cells}; argk[name] = {c: None for c in sp.cells}; rng[name] = {}; rowsall[name] = {c: [] for c in sp.cells}
        rows = rowsall[name]; kk = tuple(key) + (-9,) * (4 - keylen)
        for c in sp.cells:
            for a, v in dict(getattr(item, c)).items():
                types[name][c].add(type(v).__name__)
                a = a if isinstance(a, tuple) else (a,)
                a = tuple(code(x) if isinstance(x, str) else x for x in a)
                if len(a) > 2 or not all(isinstance(x, (int, np.integer)) and not isinstance(x, bool) for x in a):
                    argk[name][c] = tuple("float" if isinstance(x, float) else "int" if isinstance(x, (int, np.integer)) else "other" for x in a); continue
                argk[name][c] = ("int",) * len(a)
                lo, hi = rng[name].get(c, ([10**9] * len(a), [-10**9] * len(a)))
                rng[name][c] = ([min(x, int(y)) for x, y in zip(lo, a)], [max(x, int(y)) for x, y in zip(hi, a)])
                if keep and isinstance(v, (int, float, bool, np.generic)):
                    rows[c].append(kk + tuple(float(x) for x in a) + (0.0,) * (2 - len(a)) + (float(v),))
    def flush(name):
        for c, r in rowsall[name].items():
            if r:
                np.array(r, dtype="float64").tofile(f"{OUT}/ref/{name}__{c}.bin"); refmeta[f"{name}__{c}"] = dict(rows=len(r), nargs=len(argk[name][c]))
        rowsall[name] = None
    t0 = time.perf_counter(); harvest_s = 0.0
    pv = {}; cf = {}
    for m in months:
        offs = list(V.projection_months(m))
        for i in ids:
            for key in [-1] + keys:
                item = V(m, i, S, key)
                pv[m, i, key] = item.liability_pv()
                if key == -1: cf[m, i] = [item.cashflow_at_offset(k) for k in offs]
                th = time.perf_counter(); harvest(V, (m, i, S, key), item, 4, (m, key) in full); harvest_s += time.perf_counter() - th
                del item, V[m, i, S, key]
    dv, cs = [], []
    for m in months:
        base = 0.0
        for i in ids: base += pv[m, i, -1]
        offs = list(V.projection_months(m)); tot = [0.0] * len(offs)
        for i in ids:
            for k in range(len(offs)): tot[k] += cf[m, i][k]
        rdv, rcs = [], []
        for key in keys:
            sh = 0.0
            for i in ids: sh += pv[m, i, key]
            rdv.append(base - sh)
            mk = M(m + 1, S, key); disc = [mk.price(m + k + 2) for k in offs]
            rcs.append(base - float(-np.dot(tuple(tot), disc)))
        dv.append(rdv); cs.append(rcs)
    run_s = time.perf_counter() - t0 - harvest_s
    rep = dict(build_s=build_s, live_seconds=run_s, months=months, keys=keys, ids=ids, scen=S,
               shock_key_months=list(D.shock_key_months()), book_projection_end=int(D.book_projection_end()),
               dv01=dv, cs01=cs, dv01_hex=[[x.hex() for x in r] for r in dv], cs01_hex=[[x.hex() for x in r] for r in cs],
               dv01_total=float(np.array(dv).sum()), cs01_total=float(np.array(cs).sum()),
               liability_pv={f"{m},{i},{k}": v.hex() for (m, i, k), v in pv.items()},
               base_cf={f"{m},{i}": [x.hex() for x in v] for (m, i), v in cf.items()})
    json.dump(rep, open(OUT + "/report.json", "w"), indent=0)
    print(f"live modelx DV01: build {build_s:.1f} s; report {run_s:.1f} s; dv01_total {rep['dv01_total']!r} cs01_total {rep['cs01_total']!r}")
    # ---- data read by the formulas
    attrs, readers = set(), set()
    for sp in srcs.values():
        for src in sp.values():
            tr = ast.parse(src) if not src.lstrip().startswith("lambda") else ast.parse("x = " + src)
            for n in ast.walk(tr):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data": attrs.add(n.attr)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "data": readers.add(n.func.attr)
    meta = {}
    for a in sorted(attrs):
        v = getattr(D, a)() if a in readers else getattr(D, a)
        if isinstance(v, (list, tuple)) and all(isinstance(x, (int, np.integer)) for x in v): v = np.array(v, dtype="int64")
        if isinstance(v, np.ndarray) and v.dtype.kind in "fib":
            v2 = v.astype({"f": "float64", "i": "int64", "b": "uint8"}[v.dtype.kind])
            open(f"{OUT}/data/{a}.bin", "wb").write(v2.tobytes(order="F")); meta[a] = dict(kind="array", dtype=str(v2.dtype), shape=list(v.shape))
        elif isinstance(v, (bool, int, float, np.generic)): meta[a] = dict(kind="scalar", value=v.item() if isinstance(v, np.generic) else v)
        else: meta[a] = dict(kind="skipped", type=type(v).__name__)
    json.dump(meta, open(OUT + "/data.json", "w"), indent=1)
    # ---- scalar References
    refs = {}
    for sp in (A, V, M):
        for k in sp.refs:
            if k.startswith("_") or k in ("data", "idx"): continue
            v = getattr(sp, k)
            if isinstance(v, str): r = dict(kind="str", value=code(v), text=v)
            elif isinstance(v, bool): r = dict(kind="bool", value=v)
            elif isinstance(v, (int, np.integer)): r = dict(kind="int", value=int(v))
            elif isinstance(v, float): r = dict(kind="float", value=v.hex())
            elif isinstance(v, tuple) and all(isinstance(x, int) for x in v): r = dict(kind="inttuple", value=list(v))
            else: continue
            if k in refs and refs[k] != r and sp is not M: raise SystemExit(f"Reference {k} differs between Spaces")
            refs.setdefault(k, r)
    json.dump(dict(refs=refs, strings=strings), open(OUT + "/refs.json", "w"), indent=1)
    # ---- ESG prices on path 1
    IMAX = 40; JMAX = min(int(ESG.step_size()), 1800)
    P = np.full((IMAX + 1, JMAX + 1), np.nan)
    for i in range(IMAX + 1):
        for j in range(i, JMAX + 1): P[i, j] = ESG.P_t_T_path(i, j, S)
    open(OUT + "/esg_P.bin", "wb").write(P.tobytes(order="F"))
    # ---- Actual and Market items (still alive), then write
    for i in ids: harvest(A, (i, S), A[i, S], 2, True)
    for key3, item in dict(M.itemspaces).items():
        if key3[1] == S: harvest(M, key3, item, 3, True)
    for name in list(rowsall): flush(name)
    json.dump(refmeta, open(OUT + "/ref.json", "w"), indent=0)
    json.dump(dict(types={s: {k: sorted(v) for k, v in t.items()} for s, t in types.items()}, argkinds=argk,
                   ranges={s: {c: dict(lo=v[0], hi=v[1]) for c, v in r.items()} for s, r in rng.items()}), open(OUT + "/types.json", "w"), indent=0)
    print("reference rows:", sum(v["rows"] for v in refmeta.values()), "in", len(refmeta), "files; data skipped:", {k: v["type"] for k, v in meta.items() if v["kind"] == "skipped"})

t = threading.Thread(target=main); t.start(); t.join()
