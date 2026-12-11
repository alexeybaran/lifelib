import json, os
import numpy as np
BK = os.path.expanduser("~/ctest/lifelib/devnotes/platform-study/gpu-pilot/backends")
for l in open(f"{BK}/BACKEND-SPEC.md"):
    if "DIV0" in l or "division" in l.lower(): print("spec:", l.rstrip()[:260])
s = json.load(open(f"{BK}/schedule/myga.json"))
P, T = s["inputs"]["points"], s["inputs"]["T"]; Q = len(s["quantities"])
C = np.fromfile(os.path.expanduser("~/ctest/results/C/myga/interp-shipped/myga_results.bin")).reshape(P, Q, T)
B0 = np.fromfile(os.path.expanduser("~/ctest/results/base/myga/interp-shipped/myga_results.bin")).reshape(P, Q, T)
for p in (8, 9):
    print(f"policy {p}: C outputs bit-equal to the unchanged model's: {np.array_equal(C[p], B0[p])}")
# every platform's C outputs for policies 8, 9 against the interpreter's
for plat in ("cpp", "rust", "codon", "julia", "dotnet"):
    for form in ("loop-f64", "gpu-f64", "gpu-f32"):
        o = os.path.expanduser(f"~/ctest/results/C/myga/{plat}/{form}/myga_results.bin")
        a = np.fromfile(o).reshape(P, Q, T)
        d = np.abs(a[8:10] - C[8:10]).max()
        print(f"{plat} {form}: policies 8-9 max abs diff to interpreter {d:.3g}; bit-equal {np.array_equal(a[8:10], C[8:10])}")
