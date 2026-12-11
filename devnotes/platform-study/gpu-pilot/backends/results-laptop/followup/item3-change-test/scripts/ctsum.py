"""Item 3 tables from ~/ctest/results: per change, platform x step wall seconds and the edit-to-verified totals."""
import json, os, re
R = os.path.expanduser("~/ctest/results")
PL = ["cpp", "rust", "codon", "julia", "dotnet"]
def J(*p):
    f = os.path.join(R, *p) + ".json"
    return json.load(open(f)) if os.path.isfile(f) else None
def edit_s(X):
    t = open(f"{R}/diff-{X}.txt").read()
    return None
out = []
for X, m in (("A", "myga"), ("B", "va"), ("C", "myga")):
    cv, it = J(X, m, "convert"), J(X, m, "interp")
    shared = cv["wall_s"] + it["wall_s"] + (it.get("install_s") or 0)
    out.append(f"### Change {X} ({m.upper()})\n")
    out.append(f"Shared steps: converter {cv['wall_s']:.2f} s; reference interpreter, shipped book {it['wall_s']:.2f} s "
               f"(installing its output as the expected values {1000 * (it.get('install_s') or 0):.0f} ms). The edit itself was scripted (a few ms).\n")
    out.append("| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |")
    out.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for p in PL:
        st = {k: J(X, m, f"{p}-{k}") for k in ("lb64", "lr64", "lb32", "gb32", "gb64", "gr64", "gr32")}
        w = {k: (v["wall_s"] + (v.get("check_s") or 0)) if v else None for k, v in st.items()}
        ok = all((v and (v.get("json") or {}).get("ok")) for k, v in st.items() if v) and \
             st["lr64"]["check"].get("pass") and st["gr64"]["check"].get("pass") and all(c["pass"] for c in st["gr32"]["check"].values())
        cpu = shared + w["lb64"] + w["lr64"]
        # GPU: the GPU builds and runs; cpp's GPU binaries are its loop binaries, so its loop builds are part of it
        gpu = shared + w["gb32"] + w["gb64"] + w["gr64"] + w["gr32"] + ((w["lb64"] + (w["lb32"] or 0)) if p == "cpp" else 0)
        f = lambda x: "" if x is None else f"{x:.2f}"
        out.append(f"| {p} | {f(w['lb64'])} | {f(w['lr64'])} | {f(w['lb32'])} | {f(w['gb32'])} | {f(w['gb64'])} | {f(w['gr64'])} | {f(w['gr32'])} | **{cpu:.1f}** | **{gpu:.1f}** | {'pass' if ok else 'FAIL'} |")
    out.append("")
# C: the error reports side by side
out.append("### Change C: what each platform reports\n")
out.append("| platform | loop f64 (CPU) | GPU f64 | GPU f32 | process exit / ok |")
out.append("|---|---|---|---|---|")
it = J("C", "myga", "interp")
out.append(f"| reference interpreter | `{json.dumps({'policies_with_errors': json.loads(it['stdout'].strip().splitlines()[-1])['policies_with_errors'], 'first_error': json.loads(it['stdout'].strip().splitlines()[-1])['first_error']})}` | | | exit 0 |")
for p in PL:
    cells = []
    for k in ("lr64", "gr64", "gr32"):
        d = J("C", "myga", f"{p}-{k}")
        cells.append(f"`{json.dumps(d['json'].get('errors'), sort_keys=False)}`")
    d = J("C", "myga", f"{p}-lr64")
    out.append(f"| {p} | " + " | ".join(cells) + f" | exit {d['rc']}, ok {str(d['json'].get('ok')).lower()} |")
open(os.path.expanduser("~/ctest/results/tables.md"), "w").write("\n".join(out) + "\n")
print("\n".join(out))
