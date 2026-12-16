"""One controlled replay of the PoC 3 duplicate binder at the same O1 flags."""
from run import *
from bind import bind
import run


def legacy(root,case):
    cells,refs=revision(case)
    before=perf_counter()
    binding=bind(cells)
    result["bind_s"]=perf_counter()-before
    result["bound"]=list(binding)
    cfg,book,schema=e.stage(root,"va","base")
    lower.prepare(root,cells,refs)
    schema["quantities"].extend(lower.EXTRA)
    schema["calls"].update({k:[k] for k in lower.EXTRA})
    return "va",cfg,book,schema,cells


if __name__=="__main__":
    result={}
    run.stage=legacy
    WORK.mkdir(exist_ok=True,parents=True)
    root=Path(tempfile.mkdtemp(prefix="baseline-",dir=WORK))
    # Keep baseline artifacts outside the candidate's publication directory.
    run.OUT=root/"observations"
    result["baseline"]=trial("amount2",root)
    new,=[r for r in map(json.loads,open(sys.argv[1])) if r["case"]=="amount2"]
    for field in ("build","header","runs"):
        if field=="build":
            assert new[field]["toolchain"]==result["baseline"][field]["toolchain"]
        elif field=="runs":
            assert new[field][0]["cpu"]==result["baseline"][field][0]["cpu"]
        else:
            result["same_"+field]=new[field]==result["baseline"][field]
    print(json.dumps(result))
