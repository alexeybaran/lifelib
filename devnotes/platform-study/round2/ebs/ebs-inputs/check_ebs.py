"""Task E (PILOT-EBS-TASK.md): compare a prototype's EBS outputs with the references. Needs NumPy only.

Usage: python3 check_ebs.py OUT_DIR EBS_INPUTS
  OUT_DIR/ebs_bel.json          BEL, trial count and trial history per scenario, the maximum
  OUT_DIR/ebs_base_trial0.bin   float64 [7 quantities, T] row-major: base scenario, first trial (A0)
  OUT_DIR/ebs_base_series.bin   float64 [7 quantities, T] row-major: base scenario, last trial (the BEL)
  OUT_DIR/timing_ebs.json       fields checked for presence only (information)
Tolerances (EBS-TASK-NOTES.md explains each):
  bel, max_bel                  within 1e-9 * abs(reference); max_bel_scenario equal
  trials                        equal, every scenario
  trial_history                 same length; amounts within 1e-9 * abs(reference); values within 1e-7 * abs(reference amount)
  ebs_base_trial0.bin           every value within 1e-9 * (largest abs reference value of that quantity)
  ebs_base_series.bin           money (liab_cf, mv, cash, total_av) within 1e-8 * base BEL; total_pols within 1e-8;
                                rates (earned_rate, renewal_rate) within 1e-8, except the run-off tail months listed in
                                expected_bel.json base_tail_months (asset value below 1e-4 x BEL), reported only
Prints one line per check and a final PASS / FAIL / MISSING line; exit code 0 on PASS."""
import json
import os
import sys

import numpy as np

if len(sys.argv) != 3:
    sys.exit(__doc__)
out, IN = sys.argv[1:3]
exp = json.load(open(os.path.join(IN, "expected_bel.json")))
T = json.load(open(os.path.join(IN, "params.json")))["T"]
Q = exp["series"]
SC = exp["scenarios"]
bad = []
missing = []


def report(name, ok, msg):
    print(f"{name}: {'ok' if ok else 'FAIL'}: {msg}")
    if not ok:
        bad.append(name)


# ---- ebs_bel.json
p = os.path.join(out, "ebs_bel.json")
if not os.path.isfile(p):
    print("ebs_bel.json: MISSING"); missing.append(p)
else:
    try:
        got = json.load(open(p))
        if got.get("scenarios") != SC:
            report("scenarios", False, f"order or names differ: {got.get('scenarios')}")
        else:
            b, rb = np.array(got["bel"], float), np.array(exp["bel"])
            d = np.abs(b - rb) / np.abs(rb)
            report("bel", bool((d <= 1e-9).all()), f"{int((d <= 1e-9).sum())} of {len(SC)} within 1e-9 relative; "
                   f"max relative difference {d.max():.2e}; {int((b == rb).sum())} bit-equal")
            tr = [int(x) for x in got["trials"]]
            report("trials", tr == exp["trials"], f"{tr} (reference {exp['trials']})")
            mb = float(got["max_bel"])
            report("max_bel", abs(mb - exp["max_bel"]) <= 1e-9 * abs(exp["max_bel"])
                   and got.get("max_bel_scenario") == exp["max_bel_scenario"],
                   f"{mb!r} in {got.get('max_bel_scenario')} (reference {exp['max_bel']!r} in {exp['max_bel_scenario']})")
            h, rh = got.get("trial_history"), exp["trial_history"]
            okh, worst_a, worst_v = True, 0.0, 0.0
            if not isinstance(h, list) or len(h) != len(rh):
                okh = False
            else:
                for hs, rs in zip(h, rh):
                    if len(hs) != len(rs):
                        okh = False; continue
                    for (a, v), (ra, rv) in zip(hs, rs):
                        worst_a = max(worst_a, abs(a - ra) / abs(ra)); worst_v = max(worst_v, abs(v - rv) / abs(ra))
                okh = okh and worst_a <= 1e-9 and worst_v <= 1e-7
            report("trial_history", okh, f"amounts max relative difference {worst_a:.2e} (1e-9); values max difference / amount "
                   f"{worst_v:.2e} (1e-7)")
    except (ValueError, KeyError, TypeError) as e:
        report("ebs_bel.json", False, f"unreadable: {e!r}")


def series(name, ref_name):
    p = os.path.join(out, name)
    if not os.path.isfile(p):
        print(f"{name}: MISSING"); missing.append(p); return None, None
    ref = np.fromfile(os.path.join(IN, ref_name), dtype="<f8").reshape(len(Q), T)
    a = np.fromfile(p, dtype="<f8")
    if a.size != ref.size:
        report(name, False, f"wrong size, {a.size} values for {ref.size}"); return None, None
    return a.reshape(ref.shape), ref


# ---- base scenario, first trial: tight, well-conditioned
a, ref = series("ebs_base_trial0.bin", "expected_base_trial0.bin")
if a is not None:
    for q, name in enumerate(Q):
        scale = np.abs(ref[q]).max()
        e = np.abs(a[q] - ref[q])
        ok = (e <= 1e-9 * scale) | (a[q] == ref[q])
        report(f"trial0 {name}", bool(ok.all()), f"{int(ok.sum())} of {T} within 1e-9 x {scale:.3e}; max difference {e.max():.3e}; "
               f"{int((a[q] == ref[q]).sum())} bit-equal")

# ---- base scenario at the BEL: tolerances on the scale of the opening amount; tail rates reported only
a, ref = series("ebs_base_series.bin", "expected_base_series.bin")
if a is not None:
    bel0 = exp["bel"][0]
    tail = np.zeros(T, bool); tail[exp["base_tail_months"]] = True
    for q, name in enumerate(Q):
        e = np.abs(a[q] - ref[q])
        if name in ("liab_cf", "mv", "cash", "total_av"):
            tol, sel = 1e-8 * bel0, np.ones(T, bool)
        elif name == "total_pols":
            tol, sel = 1e-8, np.ones(T, bool)
        else:
            tol, sel = 1e-8, ~tail
        ok = (e <= tol) | (a[q] == ref[q])
        extra = f"; tail months (not checked) max difference {e[tail].max():.3e}" if not sel.all() else ""
        report(f"bel-series {name}", bool(ok[sel].all()), f"{int(ok[sel].sum())} of {int(sel.sum())} within {tol:.3e}; "
               f"max difference {e[sel].max():.3e}; {int((a[q] == ref[q]).sum())} bit-equal{extra}")

t = os.path.join(out, "timing_ebs.json")
FIELDS = ("platform", "variant", "task", "book", "threads", "workers_kind", "cores", "load_average_at_start", "process_s", "prep_s",
          "load_inputs_s", "first_run_s", "warm_runs_s", "warm_run_s", "peak_rss_mb", "n_scenario_items", "n_portfolio_items",
          "n_projection_items")
if os.path.isfile(t):
    try:
        miss = [f for f in FIELDS if f not in json.load(open(t))]
        print("timing_ebs.json: " + ("all fields present" if not miss else f"fields missing: {miss}") + " (information)")
    except ValueError as e:
        print(f"timing_ebs.json: not valid JSON ({e}) (information)")
else:
    print("timing_ebs.json: missing (information)")
final = "MISSING" if missing else ("FAIL" if bad else "PASS")
print(f"ebs: {final}" + (f" ({', '.join(os.path.basename(m) for m in missing)})" if missing else
                         (f" ({', '.join(bad)})" if bad else "")))
sys.exit(0 if final == "PASS" else 1)
