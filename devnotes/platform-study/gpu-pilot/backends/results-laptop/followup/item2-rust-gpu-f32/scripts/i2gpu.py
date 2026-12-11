"""Item 2a: GPU runs of MYGA at 1,000,000: rust main, cpp main (f32, f64) and rust with history scalars (f32),
interleaved, 3 rounds; each run's own best of its timed passes. Prints kernel (best_s) vs transfer, chunk, launches."""
import json, os, subprocess, sys
B = os.path.expanduser("~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends")
MD = os.path.expanduser("~/claude/lifelib/lifelib/libraries/uslib/products")
OUT = os.path.expanduser("~/c2/gpu")
def run(label, plat, prec, build=None, extra=None):
    out = f"{OUT}/{label}"; os.makedirs(out, exist_ok=True)
    env = dict(os.environ)
    if build: env["PILOT_BUILD_DIR"] = build
    if plat == "cpp":
        env.update(PILOT_MODELS=MD, PILOT_MODELS_DIR=MD, PILOT_DATA=os.path.expanduser("~/c1/data/myga"))
    d = f"{B}/{'rust-item2' if build and 'rb-' in build else plat}"
    p = subprocess.run([f"{d}/run.sh", "gpu-run", "myga", "1000000", prec, out], env=env, capture_output=True, text=True, cwd=d)
    try:
        js = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return {"label": label, "ok": False, "error": (p.stdout + p.stderr)[-600:]}
    js["label"] = label
    return js
cfg = [("rust-f32", "rust", "f32", None), ("cpp-f32", "cpp", "f32", None), ("rust-hs-f32", "rust", "f32", os.path.expanduser("~/c2/rb-hs")),
       ("rust-f64", "rust", "f64", None), ("cpp-f64", "cpp", "f64", None)]
res = {c[0]: [] for c in cfg}
for rnd in range(3):
    for c in (cfg if rnd % 2 == 0 else cfg[::-1]):
        r = run(*c)
        res[c[0]].append(r)
        if not r.get("ok"): print(c[0], "FAILED", r.get("error")); sys.exit(1)
json.dump(res, open(f"{OUT}/runs.json", "w"), indent=1)
print("| run | kernel best_s | h2d_s | d2h_s | transfer_s | chunk | launches | policies/s | errors |")
for k, rs in res.items():
    b = min(rs, key=lambda r: r["best_s"])
    print(f"| {k} | {b['best_s']:.4f} ({', '.join(f'{r['best_s']:.4f}' for r in rs)}) | {b['h2d_s']:.4f} | {b['d2h_s']:.4f} | {b['transfer_s']:.4f} | {b['chunk']} | {b['launches']} | {b['policies_per_s']:,.0f} | {b['errors']['policies']} |")
