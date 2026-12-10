"""Operation counts of the DV01 valuation level per item-month (shipped book, close -1), measured by counting the
interpreter's floating node evaluations:
  bump and revalue: 13 items (base + 12 keys), each a full projection;
  tangent mode: 1 item whose values carry 12 tangents (value operations + tangent element operations);
  with the stable/compensated rewrites.
    python3 dv01_ops.py -> out/dv01_ops.json
"""
import copy, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import runlib as R, transforms as TR, xinterp as X


def count(model, mode, transforms=(), curves=None):
    S, idir = R.load_schedule(model)
    if transforms: S, _ = TR.apply(S, list(transforms))
    lv = S["levels"][0]
    top = R.make(S, idir, {"prec": "f64"})
    V = R.make(lv["schedule"], idir, dict(mode, count=True))
    qi = {q: i for i, q in enumerate(top.Q)}
    X.COUNT.clear(); X.TCOUNT["elem_ops"] = 0
    months, items = 0, 0
    curves = curves or ([X.TANGENT_SHOCK] if mode.get("tangent") else [-1] + list(range(12)))
    for p in range(S["inputs"]["points"]):
        outA, *_ = top.policy(p)
        for imp in lv["imports"]:
            V.data[imp["field"]][p] = outA[qi[imp["from_quantity"]]][0]
        V.data["valuation_month"] = -1
        for k in curves:
            V.data["shock"] = k
            V.policy(p); months += V.last_L - V.last_T0; items += 1
    base_months = months / len(curves)              # policy-months of one projection
    tot = sum(X.COUNT.values())
    trans = sum(v for k, v in X.COUNT.items() if k.startswith(("pow", "expm1", "log1p", "exp", "log")))
    return {"value_ops_per_projection_month": tot / base_months, "transcendental_per_projection_month": trans / base_months,
            "tangent_elem_ops_per_projection_month": X.TCOUNT["elem_ops"] / base_months,
            "by_kind_per_projection_month": {k: round(v / base_months, 3) for k, v in sorted(X.COUNT.items())}}


if __name__ == "__main__":
    out = {}
    out["bump_13_items_f32"] = count("dv01_25bp", {"prec": "f32"})
    out["bump_13_items_f32_stable"] = count("dv01_25bp", {"prec": "f32"},
                                            ("stable_rates", "excess_growth", "stable_price", "kahan_pv"))
    out["one_item_f32"] = count("dv01_25bp", {"prec": "f32"}, curves=[-1])
    out["tangent_f32"] = count("dv01_25bp", {"prec": "f32", "tangent": True})
    json.dump(out, open(os.path.join(HERE, "out", "dv01_ops.json"), "w"), indent=1)
    for k, v in out.items():
        print(k, {a: (round(b, 1) if isinstance(b, float) else b) for a, b in v.items() if a != "by_kind_per_projection_month"})
