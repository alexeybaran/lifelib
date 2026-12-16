"""Re-derive from formula text. The original shipped vectors are evaluator inputs only."""
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter as clock

import numpy as np

HERE = Path(__file__).resolve().parent
PILOT = HERE.parent / "gpu-pilot"
CPP = PILOT / "backends/cpp"
RULES = json.loads((HERE / "contract.json").read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def require(test, msg):
    if not test:
        raise ValueError(msg)


def run(folder, *args, **env):
    p = subprocess.run(args, cwd=folder, text=True, capture_output=True,
                       env={**{k:v for k,v in os.environ.items() if not k.startswith("PILOT_")}, **env})
    if p.returncode:
        raise RuntimeError(f"{args}: {p.stdout} {p.stderr}")
    return p.stdout.strip()


def edit(old, lag):
    require(old.rstrip().endswith("* pols_if(t)"), old)
    return old.rstrip() + f" + (0.01 * premiums(t - {lag}) if t >= {lag} else 0.0)\n"


def stage(root, model, revision):
    config = PILOT / "models" / model
    cfg = read(config / "model_config.json")
    book = (config / cfg["model_dir"]).resolve()
    cfg["model_dir"] = "."
    (root / "model_config.json").write_text(json.dumps(cfg))
    if cfg.get("adjustments"):
        shutil.copy(config / "adjustments.json", root)
        shutil.copy(HERE / "bindings.json", root)
    for name in ("data.json", "refs.json"):
        shutil.copy(book / name, root)
    schema = read(book / "results.json")
    fields = ("points", "quantities", "calls", "T", "timing_policies")
    (root / "results.json").write_text(json.dumps({k:schema[k] for k in fields if k in schema}))
    formulas = read(book / "formulas.json")
    cells = formulas["Projection"]
    if revision != "base":
        lag = int(revision.removeprefix("lag"))
        cells["expenses"] = edit(cells["expenses"],lag)
    (root / "formulas.json").write_text(json.dumps(formulas))
    shutil.copy(HERE / "derive.py", root)
    shutil.copy(CPP.parent / "reference/precision.py", root)
    for folder in ("looptool", "cpp", "cpp/host"):
        dest = root / folder
        dest.mkdir()
        for f in (PILOT / ("backends" if folder.startswith("cpp") else "") / folder).iterdir():
            if f.suffix in (".py", ".h", ".cpp", ".cuh", ".sh") and f.is_file():
                shutil.copy(f, dest)
    return cfg, book, schema


def build(root, model):
    # A stale sibling file must never be selected by the generator.
    (root / "decoy/schedule").mkdir(parents=True)
    (root / f"decoy/schedule/{model}.json").write_text("STALE")
    plan = json.loads(run(root, sys.executable, "-E", "-s", "derive.py"))
    receipt = json.loads(run(root, "bash", "cpp/run.sh", "loop-build", model, "f64",
                             PILOT_CXXFLAGS_EXTRA=RULES["compiler_flags"]))
    return dict(plan=plan, build=receipt)


def verify(root, cfg, book, schema, revision, full):
    from oracle import Model
    from strict.check import compare
    model = cfg["name"]
    plan = read(root / f"schedule/{model}.json")
    outname = cfg["checker"]["shipped_out"]
    labels = [c["name"] for c in plan["month"]["cells"] if c["type"] in ("bool","i64")]
    require(labels == RULES["discrete"][model], "decision contract changed")
    shape = (schema["points"],len(schema["quantities"]),schema["T"])
    if model == "va":
        require(list(shape) == RULES["va_shape"], "VA dimensions")
    shipped = np.fromfile(book / "results_shipped.bin","<f8").reshape(shape)
    result = dict(checks={}, runs=[], discrete=labels, active=sum(schema["proj_len"]),
                  padded=shape[0]*shape[2], reference=digest(book/"results_shipped.bin"))

    def check(key, ref, cand):
        stats = compare(ref,cand)
        result["checks"][key] = stats
        require(stats["status"] == "PASS", (key,stats))

    start = clock()
    oracle = Model(root,book)
    ref, disc, cache = oracle.project(schema,labels)
    result.update(recursive_s=clock()-start, cache=cache)
    if revision == "base":
        check("shipped", shipped, ref)
    else:
        raw = Model(root,book,False).project(schema,[])[0]
        check("edited_raw", raw, ref)
        for j,q in enumerate(schema["quantities"]):
            if q in ("expenses","net_cf"):
                require(np.any(shipped[:,j]!=raw[:,j]), "edit ineffective")
            else:
                check(q, shipped[:,j], raw[:,j])
    binary = root/"cpp/build"/model/"f64/bin/pilot"
    result.update(binary_sha256=digest(binary), bytes=binary.stat().st_size,
                  header_bytes=(binary.parent/"model.h").stat().st_size,
                  dependencies=run(root,"ldd",binary))
    for mode in (["shipped","256","timing"] if full and revision=="base" else ["shipped"]):
        for workers in (RULES["workers"] if full else [1]):
            dest = Path(tempfile.mkdtemp(dir=root))
            before = clock()
            receipt = json.loads(run(root,binary,"loop-run",mode,str(workers),dest,
                                     PILOT_DATA=str(book),PILOT_REPS=str(RULES["warm_reps"])))
            receipt["process_s"] = clock()-before
            receipt["median_s"] = float(np.median(receipt["runs_s"]))
            receipt["p95_s"] = float(np.percentile(receipt["runs_s"],95))
            require(receipt["ok"] and not receipt["errors"]["flags"] and
                    receipt["precision"]=="f64" and receipt["workers"]==workers,receipt)
            key = f"{mode}-{workers}"
            if mode=="shipped":
                expected = {outname:ref,"discrete_shipped.bin":disc}
            elif mode=="timing":
                expected = {cfg["checker"]["timing_out"]:
                            np.fromfile(book/"expected_timing.bin","<f8").reshape(shape[1:])}
            else:
                total = np.zeros(shape[1:])
                for i in range(int(mode)):
                    total += shipped[i%shape[0]]
                expected = {f"totals_{mode}.bin":total}
            require(set(x.name for x in dest.iterdir()) == set(expected),key)
            receipt["hashes"] = {}
            for name,a in expected.items():
                path = dest/name
                require(path.stat().st_size == a.nbytes,name)
                check(key+name,a,np.fromfile(path,a.dtype).reshape(a.shape))
                receipt["hashes"][name] = digest(path)
            if revision=="base" and mode!="256":
                receipt["legacy"] = run(root,sys.executable,book/cfg["checker"]["script"],mode,dest,book)
            result["runs"].append(receipt)
    return result


def fingerprint(root):
    paths = sorted(p for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
    return hashlib.sha256(json.dumps([[(str(f.relative_to(root)),digest(f)) for f in paths],
                                      RULES,run(root,"g++","--version")]).encode()).hexdigest()


def summary(plan):
    return [json.dumps({k:c[k] for k in ("name","delay","type","ring_depth","ring_size","formula")
                        if k in c},sort_keys=True)+"\n" for c in plan["month"]["cells"]]


def main():
    mode, = sys.argv[1:]
    require(mode in ("smoke","full"),mode)
    parent = HERE / "build"
    parent.mkdir(exist_ok=True)
    journal = Path(tempfile.mkdtemp(dir=parent,prefix=mode))
    print(journal,flush=True)
    if mode=="smoke":
        RULES["compiler_flags"] += " -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE"
    for case in RULES[mode]:
        start = clock()
        model,revision = case.split("/")
        root = journal/case
        root.mkdir(parents=True)
        cfg,book,schema = stage(root,model,revision)
        inputs = {p.name:digest(p) for p in sorted((book/"data").glob("*.bin"))}
        manifest = dict(case=case, code=fingerprint(root), inputs=inputs,
                        lanes=list(range(schema["points"])), outputs=schema["quantities"],
                        lengths=schema["proj_len"], rules=RULES)
        (journal/(case.replace("/","-")+".manifest.json")).write_text(json.dumps(manifest,indent=1))
        data = build(root,model)
        data["through_build_s"] = clock()-start
        schedule = root/f"schedule/{model}.json"
        data["schedule_sha256"] = digest(schedule)
        data.update(verify(root,cfg,book,schema,revision,mode=="full"))
        data["wall_s"] = clock()-start
        if revision!="base":
            base = read(root.parent/"base/schedule/va.json")
            patch = difflib.unified_diff(summary(base),summary(read(schedule)),"base",revision)
            (journal/(revision+".diff")).write_text("".join(patch))
        (journal/(case.replace("/","-")+".json")).write_text(json.dumps(data,indent=1))
        print(case,"PASS",data["wall_s"],flush=True)
    from cross import main as cross
    from interactive import sparse, unseen
    cross(journal/"va")
    for key, result in (("sparse",sparse()),("unseen",unseen(journal/"va/lag2"))):
        (journal/(key+".json")).write_text(json.dumps(result,indent=1))
        print(key,"PASS",flush=True)


if __name__=="__main__":
    main()
