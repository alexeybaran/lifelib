"""Model-only changes to the typed exported definitions."""
from model import definitions, RAW


def revision(case):
    if case == "annual":
        cells, refs = definitions("base")
        source, tail = cells["is_wd_year"].rsplit("    return False", 1)
        cells["is_wd_year"] = source + """    if subaccount_count() == 3 and policy_year(t) == 1:
        return True
    return False""" + tail
    elif case == "h1":
        cells, refs = definitions("amount2")
        cells["fee_by_amount"] = """def fee_by_amount(x: float) -> float:
    return 0.01375 * x + 0.125 if x > 0.0 else 0.0"""
    elif case == "h2":
        cells, refs = definitions("base")
        cells["av_pp"] += " + (2.75 if t == 1 and subaccount_count() == 3 else 0.0)"
    else:
        return definitions(case)
    return cells, refs


def product(case, raw):
    if case == "myga-transfer":
        return {"expenses": raw["expenses"].rstrip() + " + fee_by_amount(pols_if(t))",
                "fee_by_amount": "def fee_by_amount(x: float) -> float: return 0.1875 * x"}, {}
    return {}, {}
