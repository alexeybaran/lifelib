import ast
import csv
import difflib
import hashlib
import json
from pathlib import Path

study = Path("devnotes/platform-study")
with (study / "platform-choice/ownership.csv").open(encoding="utf-8") as f:
    old = list(csv.DictReader(f))
for route, total in (("P", 6506), ("C", 14580), ("J", 7716), ("shared", 1733)):
    assert sum(int(r["excluding_blank_and_line_comments"])
               for r in old if r["route"] == route) == total
assert sum(int(r["excluding_blank_and_line_comments"]) for r in old
           if r["route"] == "P" and r["role"] == "authored") == 109

def prior(path, *routes):
    data = (study / path).read_bytes()
    for route in routes:
        row, = [r for r in old if r["file"] == path and r["route"] == route]
        assert hashlib.sha256(data).hexdigest() == row["sha256"], path
    return data.decode("utf-8")

def lines(source, marker="#", skip=()):
    return [s.strip() for i, s in enumerate(source.splitlines(), 1)
            if i not in skip and s.strip() and not s.lstrip().startswith(marker)]

def py_counts(source):
    doc = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if ast.get_docstring(node, clean=False) is not None:
                span = node.body[0]
                doc.update(range(span.lineno, span.end_lineno + 1))
    return len(lines(source)), len(lines(source, skip=doc))

def cs(name):
    return lines(prior(f"native-performance-recovery/cs/models/{name}.cs", "C"), "//")

expected = {"myga": (127, 1472, 584, 1511, 1014, 590, 562),
            "va": (196, 2294, 1078, 2492, 1720, 1095, 1083),
            "ulsg": (134, 1766, 547, 1463, 971, 267, 263)}
for product, target in expected.items():
    book = "unseen" if product == "ulsg" else product
    path = study / "round2" / (book + "-inputs") / "formulas.json"
    cells = json.loads(path.read_text(encoding="utf-8"))["Projection"]
    raw, clean = zip(*(py_counts(src) for src in cells.values()))
    jl = prior(f"native-study/julia/models/{product}.jl", "J")
    fx = lines(prior(f"native-study/fixtures/{product}.json", "C", "J"))
    first = next(i for i, s in enumerate(fx) if s.startswith('"policy_metadata"'))
    assert fx[-2:] == ["]", "}"]
    measured = (len(cells), sum(raw), sum(clean), len(cs(product)),
                len(lines(jl)), len(fx), len(fx) - 1 - first)
    print(product, measured)
    assert measured == target
for case, count in (("h1", 2491), ("h2", 2490)):
    variant = cs(case)
    matcher = difflib.SequenceMatcher(None, cs("va"), variant, autojunk=False)
    same = sum(m.size for m in matcher.get_matching_blocks())
    assert (len(variant), same) == (count, 2479)
    print(case, len(variant), same)
assert len(lines(prior("verified/contract.json", "C", "J"))) == 94
print("Historical inventory reproduced. Engine ownership still requires an audit.")
