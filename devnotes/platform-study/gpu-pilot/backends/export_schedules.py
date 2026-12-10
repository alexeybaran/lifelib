"""Regenerate backends/schedule/<model>.json for the three pilot models from their formulas and model_config.json.

    python3 backends/export_schedules.py [--no-stable-forms] [myga ulsg va]

--no-stable-forms turns off the converter's stable single-precision forms (looptool/stable_forms.py; on by default).
"""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from looptool.export_schedule import export          # noqa: E402
sys.path.insert(0, os.path.join(HERE, "reference"))
from precision import annotate                         # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("--")]
SF = False if "--no-stable-forms" in sys.argv else None
for m in (args or ["myga", "ulsg", "va"]):
    cfg = os.path.join(ROOT, "models", m, "model_config.json")
    c = json.load(open(cfg))
    in_dir = os.path.normpath(os.path.join(ROOT, "models", m, c["model_dir"]))
    out = os.path.join(HERE, "schedule", f"{m}.json")
    t = time.perf_counter()
    d = export(cfg, os.path.relpath(in_dir, os.path.dirname(out)).replace(os.sep, "/"), SF)
    pf = os.path.join(ROOT, "models", m, "precision.json")       # the model's declared double set
    pj = json.load(open(pf)) if os.path.isfile(pf) else {"double": []}
    d["precision"] = {"double": pj["double"], "evidence": pj.get("evidence"),
                      "builds": "f64: every floating value binary64; f32: every one binary32; mixed: binary32 except the "
                                "double set; each floating node's mixed precision is its \"p\" (d or r)"}
    annotate(d)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="\n") as f:
        json.dump(d, f, indent=1)
        f.write("\n")
    print(f"{m}: {out} {d['counts']} ({time.perf_counter() - t:.1f} s)")
