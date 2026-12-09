"""Round 2 (generalised from review-experiments/sec/dump_va.py: any *_SEC model folder; outputs = every result_* cell).
Usage: /root/.venv-alm/bin/python dump_model.py OUT_DIR MODEL_DIR
Run the live model (modelx) for every model point, time it, and
write what a port needs, in neutral files:
  data/NAME.bin + data.json   every Data value the Projection formulas read (arrays in column-major order)
  refs.json                   the scalar References of Projection (strings numbered, see `strings`)
  types.json                  the Python type each Projection cell returned, and the argument ranges seen
                              (as modelx-cython learns them from a sample)
  ref/CELL.bin + ref.json     every cached scalar value of every cell, for every model point:
                              rows of float64 [point index, arg1, arg2, arg3, value]

"""
import ast, json, os, sys, time
import numpy as np
import modelx as mx

OUT = sys.argv[1]
os.makedirs(OUT + "/data", exist_ok=True); os.makedirs(OUT + "/ref", exist_ok=True)
MODELDIR = sys.argv[2]
t0 = time.perf_counter()
model = mx.read_model(MODELDIR)
load_s = time.perf_counter() - t0
P, D = model.Projection, model.Data
n_points = len(D.model_point_table())

tree = ast.parse(open(MODELDIR + "/Projection/__init__.py").read())
attrs = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data"}
readers = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
           and isinstance(n.func.value, ast.Name) and n.func.value.id == "data"}
meta = {}
for a in sorted(attrs):
    v = getattr(D, a)() if a in readers else getattr(D, a)
    if isinstance(v, np.ndarray) and v.dtype.kind in "fib":
        v2 = v.astype({"f": "float64", "i": "int64", "b": "uint8"}[v.dtype.kind])
        open(f"{OUT}/data/{a}.bin", "wb").write(v2.tobytes(order="F"))
        meta[a] = dict(kind="array", dtype=str(v2.dtype), shape=list(v.shape))
    elif isinstance(v, (bool, int, float, np.generic)):
        meta[a] = dict(kind="scalar", value=v.item() if isinstance(v, np.generic) else v)
    else:
        meta[a] = dict(kind="skipped", type=type(v).__name__)
json.dump(meta, open(OUT + "/data.json", "w"), indent=1)

strings = {}
def code(s):
    return strings.setdefault(s, len(strings) + 1)
refs = {}
for n in tree.body:
    if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and not n.targets[0].id.startswith("_"):
        k = n.targets[0].id
        if k in ("data", "idx"): continue
        v = getattr(P, k)
        if isinstance(v, str): refs[k] = dict(kind="str", value=code(v), text=v)
        elif isinstance(v, bool): refs[k] = dict(kind="bool", value=v)
        elif isinstance(v, int): refs[k] = dict(kind="int", value=v)
        elif isinstance(v, float): refs[k] = dict(kind="float", value=v.hex())

cell_names = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
outs = tuple(c for c in cell_names if c.startswith("result_"))
types = {c: set() for c in cell_names}
argkinds = {c: None for c in cell_names}
rows = {c: [] for c in cell_names}
t0 = time.perf_counter(); months = 0
for i in range(n_points):
    sp = P[i]
    for o in outs: getattr(sp, o)()
    months += sp.proj_len()
    for c in cell_names:
        if c in outs or c == "model_point": continue
        for k, v in dict(getattr(sp, c)).items():
            types[c].add(type(v).__name__)
            if not isinstance(v, (int, float, bool, np.generic)): continue
            k = k if isinstance(k, tuple) else (k,)
            kk = tuple(code(a) if isinstance(a, str) else a for a in k)
            kinds = tuple("float" if isinstance(a, float) else "str" if isinstance(a0, str) else "int" for a, a0 in zip(kk, k))
            argkinds[c] = kinds
            if "float" in kinds or len(kk) > 3: continue
            rows[c].append((i,) + tuple(float(a) for a in kk) + (0.0,) * (3 - len(kk)) + (float(v),))
run_s = time.perf_counter() - t0
ref = {}
for c, r in rows.items():
    if not r: continue
    a = np.array(r, dtype="float64")
    a.tofile(f"{OUT}/ref/{c}.bin")
    nargs = len(argkinds[c])
    ref[c] = dict(rows=len(r), nargs=nargs, lo=[int(a[:, 1 + j].min()) for j in range(nargs)], hi=[int(a[:, 1 + j].max()) for j in range(nargs)])
json.dump(ref, open(OUT + "/ref.json", "w"), indent=1)
json.dump(dict(refs=refs, strings=strings), open(OUT + "/refs.json", "w"), indent=1)
json.dump(dict(types={k: sorted(v) for k, v in types.items()}, argkinds=argkinds, n_points=n_points, months=months), open(OUT + "/types.json", "w"), indent=1)
ncached = sum(v["rows"] for v in ref.values())
print(f"live modelx: load {load_s:.2f} s; {n_points} points, {months} policy-months, {ncached} cached scalar cell values in {run_s:.2f} s "
      f"= {run_s / months * 1e6:.0f} us per policy-month, {run_s / ncached * 1e9:.0f} ns per cell value")
print("data values skipped:", {k: v["type"] for k, v in meta.items() if v["kind"] == "skipped"})
print("string codes:", strings)
