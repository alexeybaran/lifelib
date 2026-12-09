"""Round 2: write the source of every Cell of the live DV01 model's Actual, Valuation and Market Spaces as
JSON {space: {cell name: source}} (a Cell's name can differ from the name in its `def`: contract_net_cf).
Usage: PYTHONPATH=<repo> /root/.venv-alm/bin/python dump_formulas.py OUT.json"""
import json, sys
from lifelib.libraries.uslib.products.fixed_deferred_annuity.dv01_sec import build_model
m = build_model()
out = {sp.name: {n: c.formula.source for n, c in sp.cells.items()} for sp in (m.Actual, m.Valuation, m.Market)}
out["_params"] = {sp.name: list(sp.parameters) for sp in (m.Actual, m.Valuation, m.Market)}
json.dump(out, open(sys.argv[1], "w"), indent=1)
print({k: len(v) for k, v in out.items()})
