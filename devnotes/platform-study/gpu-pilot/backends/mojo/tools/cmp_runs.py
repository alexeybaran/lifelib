"""Where two runs of the same model and book part (check-time tool): the device's output against the CPU execution's
(gpu-check-cpu, build/check/MODEL/PREC) or against the reference. Single-level models: the shipped per-policy file
[P][Q][T]; DV01: liability_pv.bin [P][closes][curves] and the report files.
    python3 tools/cmp_runs.py MODEL DIR_A DIR_B [--rel 1e-10]
Prints, per quantity, how many values differ beyond --rel (relative to the policy's largest value of it), and the
policies and the first month where they start."""
import argparse, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("model"); ap.add_argument("a"); ap.add_argument("b"); ap.add_argument("--rel", type=float, default=1e-10)
x = ap.parse_args()
S = json.load(open(os.path.join(HERE, "..", "..", "schedule", x.model + ".json")))
if S.get("levels"):
    nc, nk = len(S["report"]["closes"]), len(S["report"]["curves"])
    for f in ("liability_pv.bin", "dv01.bin", "dv01_device.bin", "cs01.bin"):
        pa, pb = os.path.join(x.a, f), os.path.join(x.b, f)
        if not (os.path.exists(pa) and os.path.exists(pb)):
            print(f"{f}: missing in one run"); continue
        A, B = np.fromfile(pa, "<f8"), np.fromfile(pb, "<f8")
        r = np.abs(A - B) / np.maximum(np.abs(B), 1e-300)
        print(f"{f}: {int((r > x.rel).sum())} of {A.size} differ beyond {x.rel:g}; max rel {r.max():.3e}")
        if f == "liability_pv.bin" and (r > x.rel).any():
            R = r.reshape(-1, nc, nk)
            bad = np.argwhere(R > x.rel)
            pols = sorted(set(int(p) for p in bad[:, 0]))
            print(f"  policies: {pols[:30]}{' ...' if len(pols) > 30 else ''} ({len(pols)} of {R.shape[0]})")
            items = sorted(set((int(c), int(k)) for _, c, k in bad))
            print(f"  (close, curve) items: {items[:40]}")
else:
    Q = [q["name"] for q in S["quantities"]]
    f = S["check"]["shipped_out"]
    A = np.fromfile(os.path.join(x.a, f), "<f8"); B = np.fromfile(os.path.join(x.b, f), "<f8")
    P = S["inputs"]["points"]; A = A.reshape(P, len(Q), -1); B = B.reshape(P, len(Q), -1)
    scale = np.maximum(np.abs(B).max(axis=2, keepdims=True), 1e-300)
    R = np.abs(A - B) / scale
    for qi, q in enumerate(Q):
        bad = np.argwhere(R[:, qi, :] > x.rel)
        if len(bad) == 0:
            continue
        pols = sorted(set(int(p) for p in bad[:, 0]))
        first = {p: int(bad[bad[:, 0] == p][:, 1].min()) for p in pols[:10]}
        print(f"{q}: {len(bad)} values in {len(pols)} policies; max rel {R[:, qi, :].max():.3e}; "
              f"first month per policy {first}")
    print(f"all quantities: {int((R > x.rel).sum())} of {R.size} values differ beyond {x.rel:g}")
