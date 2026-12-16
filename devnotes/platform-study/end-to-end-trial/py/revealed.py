"""Nonblind evaluator changes. Supply one model-only revision at a time."""
from run import *
import compiler


def changed(case):
    if case == "new1":
        cells, refs = revision("base")
        cells["expenses"] += " + (0.0175 * premiums(t - 5) if t >= 5 else 0.0)"
        return cells, refs
    if case == "new2":
        cells, refs = revision("amount2")
        cells["fee_by_amount"] = """def fee_by_amount(x: float) -> float:
    return 0.03 * x if 0.0 < x and x < 20000.0 else 0.02 * x"""
        return cells, refs
    return revision(case)


if __name__=="__main__":
    compiler.revision = changed
    WORK.mkdir(exist_ok=True,parents=True)
    for case in sys.argv[1:]:
        root = Path(tempfile.mkdtemp(prefix=case+"-",dir=WORK))
        print(json.dumps(trial(case,root)),flush=True)
