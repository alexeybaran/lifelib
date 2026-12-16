"""One additional VA reporting Cell exercises wrap, prologue and flush."""
from experiment import HERE, RULES, stage, run, read, require, build, digest
from strict.check import compare
from oracle import Model
import numpy as np
import tempfile
import json
from pathlib import Path


def main():
    root = Path(tempfile.mkdtemp(dir=HERE/"build",prefix="stress"))
    cfg,book,schema = stage(root,"va","base")
    formulas = read(root/"formulas.json")
    cells = formulas["Projection"]
    cells["report_probe"] = """def report_probe(t):
    old = premiums(t - 13) if t >= 13 else 0.0
    future = premiums(t + 1) if t + 1 < proj_len() else 0.0
    return old + future
"""
    (root/"formulas.json").write_text(json.dumps(formulas))
    schema["calls"]["report_probe"] = ["report_probe"]
    schema["quantities"].append("report_probe")
    export = read(root/"results.json")
    for key in ("quantities","calls"):
        export[key] = schema[key]
    (root/"results.json").write_text(json.dumps(export))
    RULES["compiler_flags"] += " -O1 -fno-lto -DPILOT_CPU_NOFORCEINLINE"
    receipt = build(root,"va")
    plan = read(root/"schedule/va.json")
    labels = [x["name"] for x in plan["month"]["cells"] if x["type"] in ("bool","i64")]
    require(labels == RULES["discrete"]["va"],labels)
    exe = root/"cpp/build/va/f64/bin/pilot"
    result = json.loads(run(root,exe,"loop-run","shipped","1","out",PILOT_DATA=str(book),PILOT_REPS="1"))
    require(result["errors"]["flags"]==0,result)
    ref,disc,_ = Model(root,book).project(schema,labels)
    baseline = np.fromfile(book/"results_shipped.bin","<f8").reshape(23,20,735)
    expected = np.zeros_like(ref)
    expected[:,:20] = baseline
    for i,n in enumerate(schema["proj_len"]):
        if n>13:
            expected[i,20,13:n] = baseline[i,2,:n-13]
        expected[i,20,:n-1] += baseline[i,2,1:n]
    checks = dict(oracle=compare(expected,ref))
    for name,x in (("va_results.bin",expected),("discrete_shipped.bin",disc)):
        checks[name] = compare(x,np.fromfile(root/"out"/name,x.dtype).reshape(x.shape))
    require(all(v["status"]=="PASS" for v in checks.values()),checks)
    selected = [{k:v for k,v in c.items() if k in ("name","delay","ring_depth","ring_size")}
                for c in plan["month"]["cells"] if c["name"] in ("report_probe","premiums")]
    print(json.dumps(dict(receipt=receipt,result=result,checks=checks,cells=selected,
                          source=cells["report_probe"],hash=digest(exe)),indent=2))


if __name__=="__main__":
    main()
