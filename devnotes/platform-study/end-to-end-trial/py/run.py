import os
import shutil
import tempfile
import traceback
import numpy as np
from compiler import *
from oracle import Model
from regression import errors

BASE = Path(os.environ.get("POC4_HOME", "/workspace"))
OUT = BASE / "poc4-out/py"
WORK = BASE / "poc4-py"
BOOKS = BASE / "poc4-books"
CASES = list(dict.fromkeys(["base", "amount2", "annual", *e.read(A / "manifest.json")["cases"].split(),
                            "h1", "h2", "myga-base", "myga-transfer", "ulsg-base"]))


def variants(case, book):
    if "-" in case:
        yield case, book
        return
    yield case + "-2", book
    if case in {"annual", "quarter", "quarterdoc", "credit", "h2"}:
        yield case + "-3", BOOKS / ("h2" if case == "h2" else "3")
    if case == "credit":
        yield case + "-4", BOOKS / "4"


def recursive(root, book, schema, model, cells):
    m = Model(root, book, False)
    if model == "va":
        tree = fn(annual_split(cells)["is_wd_year"])
        tree.name = "wd_in_year"
        for n in ast.walk(tree):
            if isinstance(n, ast.For):
                stop = n.iter.args[-1]
                n.iter.args[-1] = expr(f"min({ast.unparse(stop)}, t + 1)")
        m.code[tree.name] = compile(ast.unparse(tree), tree.name, "exec")
    labels = e.RULES["discrete"][model]
    for label in labels:
        if label not in m.code:
            source = e.read(root / "adjustments.json")["cells"][label]
            m.code[label] = compile(source,label,"exec")
    values, disc, cache = m.project(schema, labels)
    ids = np.array([m.policy(i)["point_id"]() for i in range(len(values))], "<i8")
    return (values, disc, ids), cache


def store(key, mode, outputs):
    dest = OUT / mode / key
    dest.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, a in zip(["values","discrete","ids","flags"],
                       (*outputs, np.zeros(len(outputs[0]), "<i8"))):
        path = dest / (name + ".bin")
        a.tofile(path)
        hashes[name] = e.digest(path)
    return hashes


def trial(case, root):
    start = perf_counter()
    model, cfg, shipped, schema, cells = stage(root, case)
    manifest = dict(case=case, stage=str(root), source=e.digest(root/"formulas.json"),
                    refs=e.digest(root/"refs.json"), compiler=e.fingerprint(root),
                    schema=e.digest(root/"results.json"), runs=[])
    if (root/"adjustments.json").exists():
        manifest["overlay"] = e.digest(root/"adjustments.json")
    manifest["stage_s"] = perf_counter() - start
    manifest.update(e.build(root, model))
    plan_path = root / f"schedule/{model}.json"
    plan = e.read(plan_path)
    labels = [x["name"] for x in plan["month"]["cells"] if x["type"]!="f64"]
    if labels != e.RULES["discrete"][model]:
        raise ValueError(labels)
    if [x["name"] for x in plan["quantities"]] != schema["quantities"]:
        raise ValueError("schema")
    binary = root / f"cpp/build/{model}/f64/bin/pilot"
    manifest.update(schedule=e.digest(plan_path), binary=e.digest(binary),
                    header=e.digest(binary.parent/"model.h"), cuda=e.digest(binary.parent/"kernel.cu"),
                    abi={x["name"]:x["abi"] for x in plan["keyed_functions"]},
                    build_wall=perf_counter()-start)
    for key, book in variants(case, shipped):
        dest = root/key
        dest.mkdir()
        t = perf_counter()
        if model == "va":
            from worker import domain
            domain(book)
        r = json.loads(e.run(root, binary, "loop-run", "shipped","1",dest,
                             PILOT_DATA=str(book),PILOT_REPS="1"))
        if not r["ok"] or r["errors"]["flags"] or r["precision"]!="f64":
            raise ValueError(r)
        run = dict(key=key, worker=r, process_wall=perf_counter()-t,
                   data=e.digest(book/"data.json"),
                   inputs={p.name:e.digest(p) for p in (book/"data").glob("*.bin")})
        t = perf_counter()
        actual, cache = recursive(root, book, schema, model, cells)
        run.update(recursive_s=perf_counter()-t, cache=cache)
        files = [cfg["checker"]["shipped_out"], "discrete_shipped.bin", "policy.bin"]
        cpu = [np.fromfile(dest/name,a.dtype).reshape(a.shape) for name,a in zip(files,actual)]
        run["mismatch"] = [int(errors(actual[0],cpu[0]).sum()),
                           *(int(np.count_nonzero(a!=b)) for a,b in zip(actual[1:],cpu[1:]))]
        if any(run["mismatch"]):
            raise ValueError(run["mismatch"])
        run["cpu"] = store(key,"cpu",cpu)
        run["recursive"] = store(key,"recursive",actual)
        run["wall"] = perf_counter()-start
        manifest["runs"].append(run)
        print(key, run["mismatch"], run["wall"], file=sys.stderr, flush=True)
    return manifest


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True,parents=True)
    failed = False
    for case in sys.argv[1:] or CASES:
        root = Path(tempfile.mkdtemp(prefix=case+"-",dir=WORK))
        try:
            print(json.dumps(trial(case,root)),flush=True)
        except Exception:
            failed = True
            print(json.dumps(dict(case=case,stage=str(root),failure=traceback.format_exc())),flush=True)
            traceback.print_exc()
    sys.exit(failed)
