"""Refusals before emission, plus structural history and typed key evidence."""
import hashlib
from run import *
from worker import domain
from fixtures import array


def refusal(name, operation):
    try:
        operation()
    except ValueError as exc:
        return {"test":name, "error":str(exc)}
    raise AssertionError(name)


def checks():
    reports = []
    cells,_ = revision("annual")
    cells["is_wd_year"] = cells["is_wd_year"].replace("policy_year(t)","is_wd_taken(t)",1)
    reports.append(refusal("mutated scan header", lambda: annual_split(cells)))
    cells,_ = revision("annual")
    cells["is_wd_year"] = cells["is_wd_year"].replace("policy_year(t) == 1","t == 1")
    reports.append(refusal("month-dependent suffix", lambda: annual_split(cells)))
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"book"
        shutil.copytree(BOOKS/"3",path)
        array(path,"fund_sub_count","r+")[1]=10
        reports.append(refusal("width 10", lambda:domain(path)))
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        e.stage(path,"va","base")
        cells,_=revision("guard")
        cells["fee_helper"]=cells["fee_helper"].replace("t >= 2","t >= 1")
        reports.append(refusal("weakened lag", lambda:lower.prepare(path,cells)))
    return reports


def history(manifests):
    results={}
    for path in manifests:
        for record in map(json.loads,open(path)):
            case=record["case"]
            if case not in {"base","amount2","annual","new1","new2"}:
                continue
            root=Path(record["stage"])
            plan=e.read(root/"schedule/va.json")
            names={"premiums","expenses","wd_in_year","lapse_wd_factor","bonus_pp"}
            result={x["name"]:{k:x.get(k) for k in ("formula","delay","ring_depth","ring_size")}
                    for x in plan["month"]["cells"] if x["name"] in names}
            result["counts"]=plan["counts"]
            result["precision"]=record["build"]["precision"]
            result["abi"]=record["abi"]
            result["compiler"]=record["compiler"]
            result["header"]=record["header"]
            results[case]=result
    return results


if __name__=="__main__":
    print(json.dumps(dict(refusals=checks(),structures=history(sys.argv[1:])),indent=2))
