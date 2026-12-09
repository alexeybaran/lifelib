"""Independent plain-Python evaluation of a model of the family from its neutral input files, optionally with
adjusted Cells overlaid: the check that a formula adjustment is itself exact, independent of the generated code.

A generalisation of the coordinator's verifiers round2/myga/eval_myga.py and round2/va/eval_va.py: no NumPy, no
generated code; data arrays read with the `array` module and indexed column-major by hand; every Cell exec'd from
its Python source and memoised per policy; `data.NAME()` or `data.NAME` as data.json's `access` says (default
call); result calls from results.json `calls` (default `Cell(t)`). Compares bit for bit with results_shipped.bin,
expected_timing.bin (timing book summed in policy index order, as the reference was) and every debugging value of
cells_Projection.bin (for Cells present in the evaluated formulas).

    python3 -I ref_eval.py INPUT_DIR [ADJUSTMENTS.json]"""
import json, os, sys, struct, threading
from array import array

IN = sys.argv[1]
ADJ = sys.argv[2] if len(sys.argv) > 2 else None
J = lambda f: json.load(open(os.path.join(IN, f)))
formulas, refs, dmeta, res = J("formulas.json")["Projection"], J("refs.json")["refs"], J("data.json"), J("results.json")
formulas = dict(formulas)
adjusted = []
if ADJ:
    for n, src in json.load(open(ADJ))["cells"].items():
        adjusted.append(n)
        formulas[n] = src


def refval(v):
    return {"int": lambda x: int(x), "bool": lambda x: bool(x), "float": float.fromhex,
            "inttuple": lambda x: tuple(x)}[v["kind"]](v["value"])


REFS = {k: refval(v) for k, v in refs.items()}
if ADJ:                                       # References added by the adjustments
    REFS.update({k: refval(v) for k, v in json.load(open(ADJ)).get("refs", {}).items()})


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
        a = array({"float64": "d", "int64": "q"}[m["dtype"]])
        a.frombytes(open(os.path.join(IN, "data", k + ".bin"), "rb").read())
        DATA[k] = Arr(a.tolist(), m["shape"])


class Data: pass


data = Data()
for k, m in dmeta.items():
    setattr(data, k, (lambda v: (lambda: v))(DATA[k]) if m.get("access", "call") == "call" else DATA[k])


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


def main():
    global OK
    Q, T, NP = res["quantities"], res["T"], res["points"]
    calls = res.get("calls") or {q: [q] for q in Q}
    arg = lambda a: a if isinstance(a, int) else REFS[a]
    ref = array("d"); ref.frombytes(open(os.path.join(IN, "results_shipped.bin"), "rb").read())
    mine = [[[0.0] * T for _ in Q] for _ in range(NP)]
    nok = nbad = 0; pols = {}
    for p in range(NP):
        ns = policy(p); pols[p] = ns; L = ns["proj_len"]()
        assert L == res["proj_len"][p]
        for t in range(L):                        # month by month, every quantity (keeps the recursion shallow)
            for q, name in enumerate(Q):
                c = calls[name]; mine[p][q][t] = float(ns[c[0]](t, *[arg(a) for a in c[1:]]))
        for q in range(len(Q)):
            for t in range(T):
                a, b = mine[p][q][t], ref[(p * len(Q) + q) * T + t]
                if struct.pack("<d", a) == struct.pack("<d", b): nok += 1
                else:
                    nbad += 1
                    if nbad < 10: print("DIFF", p, Q[q], t, a, b)
    print(f"results_shipped: {nok} of {nok + nbad} bit-equal")
    N = res["timing_policies"]; tot = [[0.0] * T for _ in Q]
    for n in range(N):
        m = mine[n % NP]
        for q in range(len(Q)):
            row, mq = tot[q], m[q]
            for t in range(T): row[t] += mq[t]
    et = array("d"); et.frombytes(open(os.path.join(IN, "expected_timing.bin"), "rb").read())
    tb = sum(struct.pack("<d", tot[q][t]) == struct.pack("<d", et[q * T + t]) for q in range(len(Q)) for t in range(T))
    print(f"expected_timing ({N} policies): {tb} of {len(Q) * T} bit-equal")
    cj = J("cells.json"); rows = array("d"); rows.frombytes(open(os.path.join(IN, "cells_Projection.bin"), "rb").read())
    dok = dbad = skip = 0; adj_seen = {}
    for i in range(0, len(rows), 6):
        cid, p, a1, a2, a3, v = rows[i:i + 6]; c = cj["cells"][int(cid)]; na = cj["nargs"][c]
        if c not in formulas:
            skip += 1; continue
        args = [int(x) for x in (a1, a2, a3)[:na]]
        if int(p) not in pols:
            pols[int(p)] = policy(int(p))
        w = pols[int(p)][c](*args)
        if c in adjusted: adj_seen[c] = adj_seen.get(c, 0) + 1
        if struct.pack("<d", float(w)) == struct.pack("<d", v): dok += 1
        else:
            dbad += 1
            if dbad < 10: print("DEBUG DIFF", c, int(p), args, w, v)
    print(f"cells_Projection: {dok} of {dok + dbad} bit-equal; adjusted Cells among them: {adj_seen}"
          + (f"; {skip} values of Cells not in the evaluated formulas skipped" if skip else ""))
    OK = nbad == 0 and dbad == 0 and tb == len(Q) * T
    print(("adjusted formulas " + ", ".join(adjusted) + ": " if adjusted else "formulas as shipped: ")
          + ("ALL REFERENCE VALUES REPRODUCED BIT FOR BIT" if OK else "MISMATCH"))


OK = False
sys.setrecursionlimit(200000); threading.stack_size(512 * 1024 * 1024)
th = threading.Thread(target=main); th.start(); th.join()
sys.exit(0 if OK else 1)
