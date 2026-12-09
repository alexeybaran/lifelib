"""Task M verification (coordinator): an independent plain-Python evaluation of MYGA_US_SEC that reads ONLY the
neutral files of myga-inputs/ (no modelx, no lifelib, no NumPy in the model evaluation: data arrays are read with
the `array` module and indexed column-major by hand). Every Cell of formulas.json is exec'd from its source and
memoised per policy. Compares bit for bit with results_shipped.bin, expected_timing.bin (sums in policy index
order) and every debugging value of cells_Projection.bin.
Usage: python3 eval_myga.py MYGA_INPUTS"""
import json, os, sys, struct
from array import array
IN = sys.argv[1]
sys.setrecursionlimit(100000)
J = lambda f: json.load(open(os.path.join(IN, f)))
formulas, refs, dmeta, res = J("formulas.json")["Projection"], J("refs.json")["refs"], J("data.json"), J("results.json")

def refval(v):
    return {"int": lambda x: int(x), "bool": lambda x: bool(x), "float": float.fromhex,
            "inttuple": lambda x: tuple(x)}[v["kind"]](v["value"])
REFS = {k: refval(v) for k, v in refs.items()}

class Arr:                                   # column-major N-d array of Python numbers
    def __init__(self, vals, shape): self.v, self.shape = vals, shape
    def __getitem__(self, k):
        k = k if isinstance(k, tuple) else (k,)
        assert len(k) == len(self.shape)
        off, stride = 0, 1
        for i, n in zip(k, self.shape):
            i = int(i); i = i + n if i < 0 else i
            assert 0 <= i < n, (k, self.shape); off += i * stride; stride *= n
        return self.v[off]
DATA = {}
for k, m in dmeta.items():
    if m["kind"] == "scalar": DATA[k] = m["value"]
    else:
        a = array({"float64": "d", "int64": "q"}[m["dtype"]]); a.frombytes(open(os.path.join(IN, "data", k + ".bin"), "rb").read())
        DATA[k] = Arr(a.tolist(), m["shape"])
class Data:
    def __getattr__(self, k):
        v = DATA[k]; return lambda: v
data = Data()

def policy(idx):
    ns = dict(REFS); ns["data"] = data; ns["idx"] = idx
    for name, src in formulas.items():
        exec(compile(src, name, "exec"), ns)
        f = ns[name]; cache = {}
        def memo(*a, _f=f, _c=cache):
            try: return _c[a]
            except KeyError:
                v = _f(*a); _c[a] = v; return v
        memo.cache = cache; ns[name] = memo
    return ns

Q, T, NP, calls = res["quantities"], res["T"], res["points"], res["calls"]
ref = array("d"); ref.frombytes(open(os.path.join(IN, "results_shipped.bin"), "rb").read())
mine = [[[0.0] * T for _ in Q] for _ in range(NP)]
nok = nbad = 0; pols = {}
for p in range(NP):
    ns = policy(p); pols[p] = ns; L = ns["proj_len"]()
    assert L == res["proj_len"][p]
    for t in range(L):                        # month by month, every quantity (keeps the recursion shallow)
        for q, name in enumerate(Q):
            c = calls[name]; mine[p][q][t] = float(ns[c[0]](t, *[REFS[a] for a in c[1:]]))
    for q in range(len(Q)):
        for t in range(T):
            a, b = mine[p][q][t], ref[(p * len(Q) + q) * T + t]
            if struct.pack("<d", a) == struct.pack("<d", b): nok += 1
            else:
                nbad += 1
                if nbad < 10: print("DIFF", p, Q[q], t, a, b)
print(f"results_shipped: {nok} of {nok + nbad} bit-equal")
# timing book: policy n = shipped point n mod NP, each (q, t) total added in index order from 0.0
N = res["timing_policies"]; tot = [[0.0] * T for _ in Q]
for n in range(N):
    m = mine[n % NP]
    for q in range(len(Q)):
        row, mq = tot[q], m[q]
        for t in range(T): row[t] += mq[t]
et = array("d"); et.frombytes(open(os.path.join(IN, "expected_timing.bin"), "rb").read())
tb = sum(struct.pack("<d", tot[q][t]) == struct.pack("<d", et[q * T + t]) for q in range(len(Q)) for t in range(T))
print(f"expected_timing ({N} policies): {tb} of {len(Q) * T} bit-equal")
# debugging values
cj = J("cells.json"); rows = array("d"); rows.frombytes(open(os.path.join(IN, "cells_Projection.bin"), "rb").read())
dok = dbad = 0
for i in range(0, len(rows), 6):
    cid, p, a1, a2, a3, v = rows[i:i + 6]; c = cj["cells"][int(cid)]; na = cj["nargs"][c]
    args = [int(x) for x in (a1, a2, a3)[:na]]
    w = pols[int(p)][c](*args)
    if struct.pack("<d", float(w)) == struct.pack("<d", v): dok += 1
    else:
        dbad += 1
        if dbad < 10: print("DEBUG DIFF", c, int(p), args, w, v)
print(f"cells_Projection: {dok} of {dok + dbad} bit-equal")
sys.exit(0 if nbad == 0 and dbad == 0 and tb == len(Q) * T else 1)
