"""Post-freeze holdout. Hand-compose decrements, compare to actual Term_US_SEC Cells."""
import ast
import csv
import hashlib
import json
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
TERM = HERE.parents[3] / "lifelib/libraries/uslib/products/term_life"
SOURCE = TERM / "Term_US_SEC/Projection/__init__.py"
POINTS = TERM / "model_point_table_sec.csv"
OUTPUTS = ("pols_if", "pols_death", "pols_conv", "pols_lapse", "pols_maturity", "claims")
CELLS = {*OUTPUTS, "pols_if_at", "pols_new_biz", "pols_surv", "pols_if_init",
         "is_active", "t_entry", "duration_mth", "expiry_mth"}


def transition(opening, new, mort, conversion, lapse, last, face):
    count = opening + new
    deaths = count * mort
    survivors = count * (1 - mort)
    converted = survivors * conversion
    remaining = survivors * (1 - conversion)
    lapses = remaining * lapse
    closing = remaining * (1 - lapse)
    maturity = closing if last else 0.0
    return closing - maturity, (count, deaths, converted, lapses, maturity, face * deaths)


def check(row, stress):
    age = int(row["age_at_entry"])
    duration = int(row["duration_mth"])
    count = float(row["policy_count"])
    face = float(row["sum_assured"])
    # Inject deterministic monthly assumptions at the slice boundary.
    ns = dict(policy_count=lambda: count, age_at_entry=lambda: age,
              sum_assured=lambda: face, duration_mth_init=lambda: duration,
              mort_rate_mth=lambda t: 0.001, lapse_rate_mth=lambda t: 0.002,
              conv_rate_mth=lambda t: stress if (t + duration) % 12 == 11 else 0.0)
    for node in ast.parse(SOURCE.read_text()).body:
        if isinstance(node, ast.FunctionDef) and node.name in CELLS:
            exec(compile(ast.Module([node], []), str(SOURCE), "exec"), ns)
            ns[node.name] = cache(ns[node.name])
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            key = node.targets[0].id
            if key in {"BEF_NB", "BEF_DECR", "expiry_age"}:
                ns[key] = ast.literal_eval(node.value)
    opening = count if duration > 0 else 0.0
    horizon = 12 * (ns["expiry_age"] - age) - duration
    for t in range(horizon):
        opening, values = transition(opening, count if duration + t == 0 else 0.0,
                                     ns["mort_rate_mth"](t), ns["conv_rate_mth"](t),
                                     ns["lapse_rate_mth"](t), t == horizon - 1, face)
        reference = tuple(ns[k](t) for k in OUTPUTS)
        if values != reference:
            raise AssertionError((row["point_id"], t, values, reference))
    if opening != 0:
        raise AssertionError("nonzero terminal balance")
    return horizon


if __name__ == "__main__":
    for line in (HERE / "frozen.sha256").read_text().splitlines():
        digest, name = line.split()
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError(f"changed since freeze: {name}")
    with POINTS.open() as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 6:
        raise AssertionError("unexpected holdout size")
    stresses = [0.0, 0.05]
    months = sum(check(row, rate) for row in rows for rate in stresses)
    print(json.dumps(dict(status="PASS", policies=len(rows), conversion=stresses,
                          months=months, outputs=OUTPUTS,
                          sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                  for p in (SOURCE, POINTS)})))
