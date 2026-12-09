"""Task M (PILOT-MYGA-TASK.md): compare a prototype's outputs for the standalone MYGA_US_SEC model with the references.
Published with the task M inputs (pilot-package/myga-inputs/).

Usage: python3 check_myga.py shipped|timing OUT_DIR MYGA_INPUTS
  shipped: OUT_DIR/myga_results.bin, float64 [14 points, 16 quantities, 495 months] row-major, against
           MYGA_INPUTS/results_shipped.bin (zero where t >= proj_len of the point)
  timing:  OUT_DIR/myga_totals.bin, float64 [16 quantities, 495 months] row-major (the 11,200-policy book),
           against MYGA_INPUTS/expected_timing.bin
Tolerance: every value within 1e-6 + 1e-10 * abs(reference); bit-equal count printed as information.
Prints a final PASS / FAIL / MISSING line; exit code 0 on PASS."""
import json, os, sys
import numpy as np

if len(sys.argv) != 4 or sys.argv[1] not in ("shipped", "timing"): sys.exit(__doc__)
kind, out, IN = sys.argv[1:4]
res = json.load(open(os.path.join(IN, "results.json")))
Q, T, NP = res["quantities"], res["T"], res["points"]
if kind == "shipped":
    name, ref = "myga_results.bin", np.fromfile(os.path.join(IN, "results_shipped.bin"), dtype="<f8").reshape(NP, len(Q), T)
else:
    name, ref = "myga_totals.bin", np.fromfile(os.path.join(IN, "expected_timing.bin"), dtype="<f8").reshape(len(Q), T)
p = os.path.join(out, name)
if not os.path.isfile(p):
    print(f"{name}: MISSING\n{kind}: MISSING"); sys.exit(1)
a = np.fromfile(p, dtype="<f8")
if a.size != ref.size:
    print(f"{name}: wrong size, {a.size} values for {ref.size}\n{kind}: FAIL"); sys.exit(1)
a = a.reshape(ref.shape)
err = np.abs(a - ref); ok = (err <= 1e-6 + 1e-10 * np.abs(ref)) | (a == ref)
qaxis = 1 if kind == "shipped" else 0
for q, c in enumerate(Q):
    sel = np.take(ok, q, axis=qaxis); e = np.take(err, q, axis=qaxis); eq = np.take(a == ref, q, axis=qaxis)
    if not sel.all() or q == 0:
        print(f"  {c}: {int(sel.sum())} of {sel.size} within tolerance, {int(eq.sum())} bit-equal, max abs difference {np.nanmax(e):.3e}")
final = "PASS" if ok.all() else "FAIL"
print(f"{name}: {int(ok.sum())} of {ok.size} within tolerance (abs 1e-6 + rel 1e-10); {int((a == ref).sum())} bit-equal; "
      f"max abs difference {float(np.nanmax(err)):.3e}")
t = os.path.join(out, "timing_myga.json")
if os.path.isfile(t):
    try:
        miss = [f for f in ("platform", "variant", "task", "book", "threads", "workers_kind", "cores", "load_average_at_start",
                            "process_s", "load_inputs_s", "first_run_s", "warm_run_s", "peak_rss_mb") if f not in json.load(open(t))]
        print("timing_myga.json: " + ("all fields present" if not miss else f"fields missing: {miss}") + " (information)")
    except ValueError as e:
        print(f"timing_myga.json: not valid JSON ({e}) (information)")
else:
    print("timing_myga.json: missing (information)")
print(f"{kind}: {final}")
sys.exit(0 if final == "PASS" else 1)
