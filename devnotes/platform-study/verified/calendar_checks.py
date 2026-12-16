"""Audit the two model-specific temporal rewrites independently of the scheduler."""
from experiment import stage, HERE, require
from oracle import Model
from pathlib import Path
import tempfile
import json


def audit(model):
    with tempfile.TemporaryDirectory(dir=HERE/"build") as directory:
        path = Path(directory)
        _,book,spec = stage(path,model,"base")
        raw,adapted = Model(path,book,False),Model(path,book)
        ages = set()
        checks = 0
        for row,length in enumerate(spec["proj_len"]):
            a,b = raw.policy(row),adapted.policy(row)
            for t in range(length):
                if model=="va":
                    if not a["is_active"](t):
                        continue
                    end = min(b["anniv_mth"](t),length-1)
                    require(t <= end <= t+11,(row,t,end))
                    require(a["is_wd_year"](end)==b["wd_in_year"](end),(row,t))
                    ages.add(end-t)
                else:
                    cap = 12*a["mort_improve_max_years"]
                    require(a["mort_improve_factor"](t)==b["mort_improve_factor"](t),(row,t))
                    if t>=cap+12:
                        require(b["mort_improve_factor"](t)==a["mort_improve_factor"](cap),(row,t))
                        ages.add(t%12)
                checks += 1
            a.clear()
            b.clear()
        require(ages==set(range(12)),ages)
        print(json.dumps(dict(model=model,count=checks,residues=sorted(ages),status="PASS")))


for model in ("va","ulsg"):
    audit(model)
