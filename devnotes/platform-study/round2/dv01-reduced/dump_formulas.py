"""Pilot (reduced scope): the source of the Cells of the reduced live DV01 model (reduce.py) that the report
reaches, by Space: {space: {cell name: source}}, plus "_params".  A Cell is kept if the report evaluated it
(types.json of dump_dv01.py lists a type for it) or if the source of a kept Cell names it (so that every
name a kept formula uses is defined).  Usage: PYTHONPATH=<repo> python dump_formulas.py DUMP_DIR OUT.json"""
import ast, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import build_model
from reduce import reduce
m = reduce(build_model())
types = json.load(open(sys.argv[1] + "/types.json"))["types"]
out = {}
for sp in (m.Actual, m.Valuation, m.Market):
    src = {n: c.formula.source for n, c in sp.cells.items()}
    keep = {n for n, t in types[sp.name].items() if t}
    todo = list(keep)
    while todo:
        n = todo.pop()
        for node in ast.walk(ast.parse(src[n])):
            if isinstance(node, ast.Name) and node.id in src and node.id not in keep:
                keep.add(node.id); todo.append(node.id)
    out[sp.name] = {n: src[n] for n in src if n in keep}
    print(sp.name, "cells", len(src), "kept", len(keep), "of which not evaluated", sorted(keep - {n for n, t in types[sp.name].items() if t}))
out["_params"] = {sp.name: list(sp.parameters) for sp in (m.Actual, m.Valuation, m.Market)}
json.dump(out, open(sys.argv[2], "w"), indent=1)
