"""Cross-check the newly derived lag-2 VA plan on the pinned .NET worker."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from strict.check import compare


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(revision, work):
    back = ROOT.parent / "gpu-pilot/backends/dotnet"
    for folder in ("gen", "src", "data"):
        shutil.copytree(back / folder, work / "dotnet" / folder,
                        ignore=shutil.ignore_patterns("bin", "obj", "build"))
    shutil.copy(back / "run.sh", work / "dotnet")
    plan = revision / "schedule/va.json"
    schedule = json.loads(plan.read_bytes())
    original_hash = sha(plan)
    schedule["inputs"]["dir"] = str(ROOT.parent / "round2/va-inputs")
    (work / "schedule").mkdir()
    (work / "schedule/va.json").write_text(json.dumps(schedule))
    options = dict(PILOT_REPS="7", PILOT_HOIST="0", PILOT_CPU_SORT="0",
                   PILOT_PIN="0", DOTNET_TieredCompilation="0")
    env = {k:v for k,v in os.environ.items() if not k.startswith("PILOT_")}
    env.update(options)
    if "STUDY_DOTNET" in env:
        env["PATH"] = str(Path(env["STUDY_DOTNET"]).parent) + os.pathsep + env["PATH"]
    print(json.dumps(dict(plan_sha256=original_hash, options=options)), flush=True)
    for args in (["loop-build", "va", "f64"], ["loop-run", "va", "shipped", "1", "f64", "out"]):
        start = time.perf_counter()
        run = subprocess.run(["bash", "dotnet/run.sh", *args], cwd=work, env=env,
                             stdout=subprocess.PIPE, text=True)
        elapsed = time.perf_counter() - start
        if run.returncode:
            print(run.stdout, file=sys.stderr)
            run.check_returncode()
        result = json.loads(run.stdout.splitlines()[-1])
        print(json.dumps(dict(result, wall_s=elapsed)), flush=True)
        if not result["ok"] or result["precision"] != "f64" or result["model"] != "va":
            raise ValueError(result)
        if args[0] == "loop-run" and (result["errors"]["policies"] or result["errors"]["flags"]
                                      or result["policies"] != 23 or result["workers"] != 1
                                      or result["book"] != "shipped" or len(result["runs_s"]) != 7):
            raise ValueError(result)
    if sha(plan) != original_hash:
        raise ValueError("schedule changed during run")
    from frozen import reference as resolve
    reference = resolve(revision)
    for folder in (reference.parent, work / "out"):
        if {p.name for p in folder.iterdir()} != {"va_results.bin", "discrete_shipped.bin"}:
            raise ValueError(f"Unexpected files in {folder}")
    discrete = sum(c["type"] in ("bool", "i64") for c in schedule["month"]["cells"])
    ok = True
    for name, dtype, qty in [("va_results.bin", "<f8", 20), ("discrete_shipped.bin", "<i8", discrete)]:
        expected = reference.parent / name
        actual = work / "out" / name
        shape = (23, qty, 735)
        if expected.stat().st_size != actual.stat().st_size or actual.stat().st_size != 8 * np.prod(shape):
            raise ValueError(f"{name} size mismatch")
        metrics = compare(np.fromfile(expected, dtype=dtype).reshape(shape),
                          np.fromfile(actual, dtype=dtype).reshape(shape))
        print(json.dumps(dict(file=name, cpp_sha256=sha(expected), dotnet_sha256=sha(actual), **metrics)))
        ok &= metrics["status"] == "PASS"
    return 0 if ok else 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(dir=ROOT / "build") as directory:
        raise SystemExit(replay(Path(sys.argv[1]).resolve(), Path(directory)))
