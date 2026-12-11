"""gpu-mathtest's argument file from tools/math_args.json (check-time tool): every traced argument, plus per model a
grid over the traced range (pow: 25 bases x 60 exponents; expm1 and log1p: 2000 points each, the edges and -inf
included where traced).   python3 tools/math_args.py OUT.bin"""
import json, os, sys
import numpy as np
J = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "math_args.json")))
f = lambda v: float(v) if not isinstance(v, str) else float(v.replace("inf", "inf"))
P, E, L = [], [], []
for m, d in J["models"].items():
    s, r = d["sample"], d["range"]
    P += [(f(a), f(b)) for a, b in s["pow"]]
    E += [f(x) for x in s["expm1"]]
    L += [f(x) for x in s["log1p"]]
    xs = np.linspace(f(r["pow"]["x_min"]), f(r["pow"]["x_max"]), 25)
    ys = np.linspace(f(r["pow"]["y_min"]), f(r["pow"]["y_max"]), 60)
    P += [(float(x), float(y)) for x in xs for y in ys]
    for lst, k, lo_floor in ((E, "expm1", -50.0), (L, "log1p", -0.999999)):
        lo, hi = f(r[k]["x_min"]), f(r[k]["x_max"])
        if lo == float("-inf"):
            lst.append(lo)
        lo = max(lo, lo_floor)
        lst += [float(x) for x in np.linspace(lo, hi, 2000)]
a = [float(len(P))] + [v for p in P for v in p] + [float(len(E))] + E + [float(len(L))] + L
np.array(a, dtype="<f8").tofile(sys.argv[1])
print(len(P), len(E), len(L))
