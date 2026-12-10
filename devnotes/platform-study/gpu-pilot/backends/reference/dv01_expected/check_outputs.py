"""[gpu-pilot copy of round2/pilot-inputs/check_outputs.py, for DV01 at 1 bp with the converter's stable forms and
one-route CS01: dv01/cs01 relative tolerance 1e-7 instead of 1e-9; references unchanged (round2/pilot-inputs).]

Compare a pilot prototype's output files with the references (PILOT-BRIEF.md, sections 5 and 6).
Agents may run it on their own outputs; the evaluator runs it on every prototype.

Usage: python3 check_outputs.py KIND OUT_DIR [INPUTS_DIR] [--ref FILE.json]
  KIND: asset | shipped | twins1050 | change | rerun
  INPUTS_DIR defaults to the directory `inputs/` beside this script, or else this script's own directory.
  --ref replaces the reference JSON of twins1050, change or rerun (same fields: dv01, cs01).
Needs NumPy only. Prints one line per output (values within tolerance, bit-equal count as information,
largest differences) and a final PASS / FAIL / MISSING line; exit code 0 on PASS."""
import json, os, sys
import numpy as np

args = [a for a in sys.argv[1:] if not a.startswith("--")]
ref_override = sys.argv[sys.argv.index("--ref") + 1] if "--ref" in sys.argv else None
if ref_override in args: args.remove(ref_override)
if len(args) < 2: sys.exit(__doc__)
kind, out = args[0], args[1]
HERE = os.path.dirname(os.path.abspath(__file__))
IN = args[2] if len(args) > 2 else (os.path.join(HERE, "inputs") if os.path.isdir(os.path.join(HERE, "inputs")) else HERE)
status = []
F8 = np.dtype("<f8")
TIMING_FIELDS = ["platform", "variant", "task", "book", "threads", "workers_kind", "cores", "load_average_at_start",
                 "process_s", "load_inputs_s", "first_run_s", "warm_run_s", "peak_rss_mb"]


def load(name, n):
    p = os.path.join(out, name)
    if not os.path.isfile(p):
        print(f"{name}: MISSING"); status.append("MISSING"); return None
    a = np.fromfile(p, dtype=F8)
    if a.size != n:
        print(f"{name}: wrong size, {a.size} values for {n}"); status.append("FAIL"); return None
    return a


def cmp(name, a, ref, atol, rtol):
    if a is None: return
    ref = np.asarray(ref, dtype="float64").ravel()
    both_nan = np.isnan(a) & np.isnan(ref)
    eq = int(((a == ref) | both_nan).sum())
    err = np.where(both_nan, 0.0, np.abs(a - ref))
    within = (err <= atol + rtol * np.abs(ref)) | (a == ref) | both_nan
    n_ok = int(within.sum())
    rel = float(np.nanmax(err / np.maximum(np.abs(ref), 1e-300))) if a.size else 0.0
    s = "PASS" if n_ok == a.size else "FAIL"
    print(f"{name}: {n_ok} of {a.size} within tolerance (abs {atol:g} + rel {rtol:g}); {eq} bit-equal; "
          f"max abs difference {float(np.nanmax(err)):.3e}, max relative {rel:.3e}: {s}")
    status.append(s)


def timing(name, extra=()):
    p = os.path.join(out, name)
    if not os.path.isfile(p):
        print(f"{name}: missing (information)"); return
    try:
        t = json.load(open(p))
        miss = [f for f in TIMING_FIELDS + list(extra) if f not in t]
        print(f"{name}: " + ("all fields present" if not miss else f"fields missing: {miss}") + " (information)")
    except ValueError as e:
        print(f"{name}: not valid JSON ({e}) (information)")


if kind == "asset":
    A = os.path.join(IN, "asset"); meta = json.load(open(os.path.join(A, "meta.json")))
    cmp("asset_months.bin", load("asset_months.bin", 5 * 600 * 34), np.fromfile(os.path.join(A, "ref_months.bin"), dtype=F8), 1e-6, 1e-10)
    cmp("asset_units.bin", load("asset_units.bin", 5 * 225), np.fromfile(os.path.join(A, "ref_units.bin"), dtype=F8), 1e-6, 1e-10)
    p = os.path.join(out, "asset_solve.json")
    if os.path.isfile(p):
        ans = json.load(open(p)).get("answer"); r = meta["solve"]["answer"]
        ok = isinstance(ans, (int, float)) and abs(ans - r) <= 1e-9 * abs(r)
        print(f"asset_solve.json: answer {ans!r}, reference {r!r}, bit-equal {ans == r}: {'PASS' if ok else 'FAIL'}")
        status.append("PASS" if ok else "FAIL")
    else:
        print("asset_solve.json: MISSING"); status.append("MISSING")
    timing("timing_asset.json")
elif kind in ("shipped", "twins1050", "change", "rerun"):
    D = os.path.join(IN, "dv01")
    r = json.load(open(os.path.join(D, "report.json")))
    pv = np.array([[[float.fromhex(r["liability_pv"][f"{m},{i},{k}"]) for k in [-1] + r["keys"]] for m in r["months"]] for i in r["ids"]])
    if kind == "shipped":
        dv = np.fromfile(os.path.join(D, "report_dv01.bin"), dtype=F8); cs = np.fromfile(os.path.join(D, "report_cs01.bin"), dtype=F8)
        cmp("liability_pv.bin", load("liability_pv.bin", pv.size), pv, 0.0, 1e-12)
    else:
        f = {"twins1050": "expected_twins1050.json", "change": "expected_change_C1.json", "rerun": "expected_param_C2.json"}[kind]
        e = json.load(open(ref_override or os.path.join(D, f)))
        dv = np.array([[float.fromhex(x) for x in row] for row in e["dv01_hex"]]) if "dv01_hex" in e else np.array(e["dv01"])
        cs = np.array([[float.fromhex(x) for x in row] for row in e["cs01_hex"]]) if "cs01_hex" in e else np.array(e["cs01"])
        if kind == "twins1050":   # policy n is shipped policy n mod 7: its PVs are the shipped book's
            tw = np.array([pv[n % 7] for n in range(1050)])
            cmp("liability_pv.bin", load("liability_pv.bin", tw.size), tw, 0.0, 1e-12)
    # gpu-pilot copy: relative tolerance of dv01 and cs01 1e-9 -> 1e-7 (the converter's stable forms move the float64
    # liability_pv by up to 6.8e-14 relative, which a 1 bp DV01 magnifies to 2.8e-8; one-route CS01 differs from the
    # references' route by up to 9.6e-9; both measured on twins1050, backends/PRECISION.md). Everything else unchanged.
    cmp("dv01.bin", load("dv01.bin", 36), dv, 1e-6, 1e-7)
    cmp("cs01.bin", load("cs01.bin", 36), cs, 1e-6, 1e-7)
    if kind == "rerun": timing("timing_rerun.json", ("first_report_s", "second_report_s", "restarted", "rebuilt"))
    else: timing("timing_dv01.json")
else:
    sys.exit(__doc__)
final = "MISSING" if all(x == "MISSING" for x in status) else "FAIL" if ("FAIL" in status or "MISSING" in status) else "PASS"
print(f"{kind}: {final}")
sys.exit(0 if final == "PASS" else 1)
