"""Run only in a fresh staging directory with an allowlist of compiler inputs."""
import ast
import hashlib
import json
from pathlib import Path
from time import perf_counter

from looptool.export_schedule import export
from precision import annotate


def validate(sources):
    functions = {}
    for name, src in sources.items():
        tree = ast.parse(src, filename=name)
        if len(tree.body) != 1 or not isinstance(tree.body[0], ast.FunctionDef):
            raise ValueError(f"{name}: require one function")
        f = tree.body[0]
        if f.name != name or f.decorator_list:
            raise ValueError(f"{name}: invalid binding")
        functions[name] = f
    for name, f in functions.items():
        params = {a.arg for a in f.args.args}
        for n in ast.walk(f):
            error = None
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in params and any(a.arg == "t" for a in f.args.args):
                error = f"reassigned parameter {n.id}"
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                g = functions.get(n.func.id)
                if g and (len(n.args) != len(g.args.args) or n.keywords):
                    error = f"arity of {g.name}"
                if not g and n.func.id not in {"range","min","max","int","float","abs","round","len","bool","ValueError","RuntimeError","IndexError","ZeroDivisionError","KeyError","OverflowError"}:
                    error = f"unresolved call {n.func.id}"
            if error:
                raise ValueError(f"{name}:{n.lineno}: {error}")


def check_bindings(model, sources):
    lock = json.loads(Path("bindings.json").read_text())[model]
    if hashlib.sha256(Path("adjustments.json").read_bytes()).hexdigest() != lock["overlay"]:
        raise ValueError("unverified adjustment revision")
    for cell, expected in lock["sources"].items():
        actual = hashlib.sha256(sources[cell].encode()).hexdigest() if cell in sources else None
        if actual != expected:
            raise ValueError(f"{cell}: adjustment would mask a changed definition")


def main():
    start = perf_counter()
    cfg = json.loads(Path("model_config.json").read_text())
    model = cfg["name"]
    sources = json.loads(Path("formulas.json").read_text())[cfg["space"]]
    validate(sources)
    if cfg.get("adjustments"):
        check_bindings(model, sources)
    raw = dict(cfg, adjustments=None)
    Path("raw.json").write_text(json.dumps(raw))
    try:
        raw_status = export("raw.json", "runtime", False)["counts"]
    except RuntimeError as exc:
        raw_status = str(exc)
    if cfg.get("adjustments"):
        adj = json.loads(Path("adjustments.json").read_text())
        sources.update(adj["cells"])
        validate(sources)
        if model == "va":
            width = json.loads(Path("data.json").read_text())["fund_sub_ids"]["shape"][1]
            if width != adj["refs"]["subaccount_positions"]["value"]:
                raise ValueError("unverified position domain")
    before = perf_counter()
    plan = export("model_config.json", "runtime", False)
    annotate(plan)
    dest = Path("schedule")
    dest.mkdir()
    (dest / f"{model}.json").write_text(json.dumps(plan))
    print(json.dumps(dict(raw=raw_status, validation_and_raw_s=before-start,
                          schedule_s=perf_counter()-before, counts=plan["counts"])))


if __name__ == "__main__":
    main()
