"""Model edits. Base functions come from the exported Projection space."""
import ast
import json
from pathlib import Path

BOOK = Path(__file__).resolve().parents[2] / "round2/va-inputs"
RAW = json.loads((BOOK / "formulas.json").read_text())["Projection"]
TAGS = json.loads((BOOK / "types.json").read_text())
TYPES, ARGS = TAGS["types"], TAGS["argkinds"]
REFS = json.loads((BOOK / "refs.json").read_text())["refs"]
OWNED = "expenses phi_glwb phi_glwb_vix av_pp is_wd_year bonus_pp lapse_wd_factor".split()


def exported(name, keep_doc):
    f, = ast.parse(RAW[name]).body
    if not keep_doc and ast.get_docstring(f) is not None:
        del f.body[0]
    f.args.args[0].annotation = ast.Name(ARGS[name][0])
    f.returns = ast.Name(TYPES[name][0])
    return ast.unparse(f)


def definitions(case):
    cells = {k: exported(k, case == "quarterdoc" and k == "phi_glwb_vix") for k in OWNED}
    refs = {}
    if case in ("lag1", "lag2"):
        n = int(case[-1])
        cells["expenses"] += f" + (0.01 * premiums(t - {n}) if t >= {n} else 0.0)"
    elif case in ("month1", "month2", "override", "restore"):
        cells["expenses"] += " + fee_by_month(t)"
        cells["fee_by_month"] = """def fee_by_month(t: int) -> float:
    return 0.01 * premiums(t - 2) if t >= 2 else 0.0"""
        if case in ("month2", "override"):
            cells["fee_by_month"] = cells["fee_by_month"].replace("0.01", "0.02")
        if case == "override":
            refs["phi_glwb_curr"] = 0.0135
    elif case in ("amount1", "amount2"):
        cells["expenses"] += " + (fee_by_amount(premiums(t - 2)) if t >= 2 else 0.0)"
        cells["fee_by_amount"] = f"""def fee_by_amount(x: float) -> float:
    return 0.0{case[-1]} * x"""
    elif case in ("quarter", "quarterdoc"):
        cells["phi_glwb_vix"] = cells["phi_glwb_vix"].replace("    if k <= 1:", """    if k == 1 and subaccount_count() == 3:
        return phi_glwb_curr + 0.001
    if k <= 1:""")
    elif case == "credit":
        cells["av_pp"] += " + (1.0 if t == 0 and subaccount_count() == 3 else 0.0)"
    elif case == "fee":
        cells["phi_glwb_vix"] = cells["phi_glwb_vix"].replace(
            "return phi_glwb_curr", "return phi_glwb_curr + 0.001", 1)
    elif case == "withdrawal":
        cells["is_wd_year"] = "def is_wd_year(t: int) -> bool: return False"
    elif case == "current":
        cells["is_wd_year"] = "def is_wd_year(t: int) -> bool: return is_active(t) and is_wd_taken(t)"
    elif case == "guard":
        cells["expenses"] += " + fee_helper(t)"
        cells["fee_helper"] = """def fee_helper(t: int) -> float:
    return partial_fee(t) if t >= 2 else 0.0"""
        cells["partial_fee"] = """def partial_fee(t: int) -> float:
    if t < 2:
        raise ValueError("eager history")
    return 0.01 * premiums(t - 2)"""
    elif case == "preissue":
        cells["expenses"] += " + (late_fee(t) if t >= 2 else 0.0)"
        cells["late_fee"] = """def late_fee(t: int) -> float:
    if not is_active(t):
        raise ValueError("outside contract")
    return 0.01 * premiums(t - 2)"""
    elif case != "base":
        raise KeyError(case)
    return cells, refs
