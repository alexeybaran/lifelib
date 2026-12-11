"""Item 3 (change test) step runner, in the scratch tree ~/ctest/lifelib. Every step is timed by wall clock.

  ct.py LABEL MODEL convert                    the converter (export_schedules.py MODEL)
  ct.py LABEL MODEL interp                     the reference interpreter, shipped book: the new expected values,
                                               installed as the scratch inputs' results_shipped.bin (manual step)
  ct.py LABEL MODEL platform PLAT [steps]      loop-build f64; loop-run shipped f64 + check; gpu-build f32, f64;
                                               gpu-run shipped f64 + check; gpu-run shipped f32 + precision test
Results: ~/ctest/results/LABEL/MODEL/<step>.json; one line per step on stdout."""
import json, os, shutil, subprocess, sys, time
S = os.path.expanduser("~/ctest/lifelib")
G = f"{S}/devnotes/platform-study/gpu-pilot"
BK = f"{G}/backends"
sys.path.insert(0, f"{BK}/runner")
import run_platforms as RP   # noqa: E402  (the scratch copy: BACK = the scratch backends)
assert RP.BACK == BK, RP.BACK
PY = f"{BK}/.venv/bin/python"
label, model, what = sys.argv[1:4]
R = os.path.expanduser(f"~/ctest/results/{label}/{model}")
os.makedirs(R, exist_ok=True)
def save(name, d):
    json.dump(d, open(f"{R}/{name}.json", "w"), indent=1, default=str)
def timed(cmd, cwd=None, env=None):
    t0 = time.perf_counter()
    p = subprocess.run(cmd, cwd=cwd, env=dict(os.environ, **(env or {})), capture_output=True, text=True)
    w = time.perf_counter() - t0
    js = None
    for ln in reversed(p.stdout.strip().splitlines()):
        try:
            js = json.loads(ln)
            if isinstance(js, dict): break
            js = None
        except ValueError:
            continue
    return w, p, js
def line(step, w, ok, extra=""):
    print(f"{label} {model} {step}: {w:.2f} s ok={ok} {extra}".rstrip(), flush=True)

if what == "convert":
    w, p, _ = timed([PY, f"{BK}/export_schedules.py", model], cwd=BK)
    save("convert", {"wall_s": w, "rc": p.returncode, "stdout": p.stdout[-3000:], "stderr": p.stderr[-5000:]})
    line("convert", w, p.returncode == 0, (p.stdout.strip().splitlines() or [""])[-1][:200] if p.returncode == 0 else p.stderr.strip()[-1500:])
elif what == "interp":
    o = f"{R}/interp-shipped"
    shutil.rmtree(o, ignore_errors=True); os.makedirs(o)
    w, p, _ = timed([PY, f"{BK}/reference/interp.py", f"{BK}/schedule/{model}.json", "--book", "shipped", "--out", o])
    s = RP.sched(model)
    inst = None
    if p.returncode == 0:
        t0 = time.perf_counter()
        shutil.copy(f"{o}/{s['check']['shipped_out']}", f"{s['_inputs']}/results_shipped.bin")
        inst = time.perf_counter() - t0
    save("interp", {"wall_s": w, "rc": p.returncode, "install_s": inst, "stdout": p.stdout[-3000:], "stderr": p.stderr[-3000:], "files": sorted(os.listdir(o))})
    line("interp", w, p.returncode == 0, (p.stdout.strip() or p.stderr.strip())[-600:])
elif what == "platform":
    plat = sys.argv[4]
    steps = sys.argv[5].split(",") if len(sys.argv) > 5 else ["lb64", "lr64", "gb32", "gb64", "gr64", "gr32"]
    s = RP.sched(model)
    # the environment the benchmark runner gives every loop/GPU command (run_platforms.Runner.env_of)
    MD = f"{S}/lifelib/libraries/uslib/products"
    dd = os.path.expanduser(f"~/ctest/data/{plat}/{model}")
    ENV = {"PILOT_MODELS": MD, "PILOT_MODELS_DIR": MD, "PILOT_MODEL_DIR": os.path.join(MD, RP.PRODUCTS[model])}
    def run(args):
        e = dict(ENV)
        if os.path.isdir(dd) and os.listdir(dd): e["PILOT_DATA"] = dd
        return timed([f"{BK}/{plat}/run.sh"] + [str(a) for a in args], cwd=f"{BK}/{plat}", env=e)
    out = lambda form, prec: f"{R}/{plat}/{form}-{prec}"
    for st in steps:
        rec = {"platform": plat, "step": st}
        if st == "dp":
            shutil.rmtree(dd, ignore_errors=True); os.makedirs(dd)
            w, p, js = run(["data-prep", model, dd])
            ok = bool(js and js.get("ok"))
            if not ok: shutil.rmtree(dd, ignore_errors=True)
            rec.update(wall_s=w, rc=p.returncode, json=js, stderr=p.stderr[-4000:], stdout_tail=p.stdout[-2000:])
            line(f"{plat} data-prep", w, ok, "" if ok else ((js or {}).get("error") or p.stderr[-800:] or p.stdout[-800:]))
        elif st in ("lb64", "lb32", "gb32", "gb64"):
            kind = "loop-build" if st.startswith("lb") else "gpu-build"
            prec = "f32" if st.endswith("32") else "f64"
            w, p, js = run([kind, model, prec])
            ok = bool(js and js.get("ok"))
            rec.update(wall_s=w, rc=p.returncode, json=js, stderr=p.stderr[-4000:], stdout_tail=p.stdout[-2000:])
            line(f"{plat} {kind} {prec}", w, ok, "" if ok else ((js or {}).get("error") or p.stderr[-800:] or p.stdout[-800:]))
        else:
            form, prec = ("loop", "f64") if st == "lr64" else ("gpu", "f64" if st == "gr64" else "f32")
            o = out(form, prec)
            shutil.rmtree(o, ignore_errors=True); os.makedirs(o)
            args = ["loop-run", model, "shipped", 1, prec, o] if form == "loop" else ["gpu-run", model, "shipped", prec, o]
            w, p, js = run(args)
            t0 = time.perf_counter()
            if prec == "f64":
                chk = RP.verify(s, RP.Refs(s), "shipped", o, prec)
                cw = time.perf_counter() - t0
                cres = {k: chk.get(k) for k in ("pass", "values", "within_tolerance", "bit_equal", "max_abs_diff", "max_err_over_tolerance", "error")}
                ok = bool(js and js.get("ok")) and chk.get("pass")
            else:
                cres = {}
                for against, ref in (("own f64", out("gpu", "f64")), ("interpreter f64", f"{R}/interp-shipped")):
                    j = f"{o}/precision_{against.split()[0]}.json"
                    pp = subprocess.run([PY, f"{BK}/precision/precision_check.py", model, ref, o, "--json", j], capture_output=True, text=True)
                    cres[against] = {"pass": (json.load(open(j)).get("pass") if os.path.isfile(j) else False), "text": pp.stdout[-1500:] + pp.stderr[-800:]}
                cw = time.perf_counter() - t0
                ok = bool(js and js.get("ok")) and all(v["pass"] for v in cres.values())
            rec.update(wall_s=w, check_s=cw, rc=p.returncode, json=js, check=cres, stderr=p.stderr[-4000:], stdout_tail=p.stdout[-3000:])
            errs = (js or {}).get("errors")
            line(f"{plat} {form}-run shipped {prec}", w, ok, f"check {cw:.2f} s; errors={json.dumps(errs)[:400]}" + ("" if js and js.get("ok") else f" error={(js or {}).get('error') or p.stderr[-600:]}"))
        save(f"{plat}-{st}", rec)
