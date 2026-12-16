"""Checked edit latency on a sparse VA request and replay on a held-out book."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
from time import perf_counter as clock
import numpy as np
from experiment import edit, HERE, RULES, read, require, run, stage, digest
from oracle import Model
from strict.check import compare


def explain(model, idx, t):
    ns = model.policy(idx)
    events = []
    def trace(frame,event,arg):
        name = frame.f_code.co_filename
        if name not in model.code:
            return None
        if name in ("expenses","premiums","premium_pp","is_active","duration_mth","pols_if"):
            if event == "call":
                events.append(dict(cell=name,args=dict(frame.f_locals),lines=[]))
                i = len(events)-1
                def collect(f,kind,value):
                    if kind=="line":
                        events[i]["lines"].append(f.f_lineno)
                    if kind=="return":
                        events[i]["value"] = value
                    return collect
                return collect
        return None
    sys.settrace(trace)
    try:
        answer = ns["expenses"](t)
    finally:
        sys.settrace(None)
    return dict(policy=idx,t=t,expenses=answer,premium=model.data.premium()[idx],
                selected_calls=events,cache_misses=sum(ns[k].cache_info().misses for k in model.code))


def sparse():
    with tempfile.TemporaryDirectory(dir=HERE/"build") as d:
        root = Path(d)
        _,book,_ = stage(root,"va","base")
        path = root/"formulas.json"
        formulas = read(path)
        cells = formulas["Projection"]
        original = cells["expenses"].rstrip()
        loaded = {}
        timings = []
        answers = []
        for i in range(102):
            started = clock()
            age = i%2+1
            cells["expenses"] = edit(original,age)
            path.write_text(json.dumps(formulas))
            rev = digest(path)
            if rev not in loaded:
                loaded[rev] = Model(root,book), Model(root,book,False)
            a,b = loaded[rev]
            result = explain(a,0,2)
            require(result["expenses"]==b.policy(0)["expenses"](2),"oracle")
            timings.append(clock()-started)
            answers.append(result["expenses"])
            if i==1:
                result["source_revision"] = rev
                result["source"] = cells["expenses"]
                lineage = result
        require(answers[0]!=answers[1] and answers==answers[:2]*51,"stale revision")
        return dict(first_two_s=timings[:2],restored_s=timings[2:],
                    p50_s=float(np.median(timings[2:])),p95_s=float(np.percentile(timings[2:],95)),
                    lineage=lineage)


def unseen(worker):
    book = HERE.parent/"round2/va-inputs"
    schema = read(book/"results.json")
    with tempfile.TemporaryDirectory(dir=HERE/"build") as d:
        custom = Path(d)
        shutil.copytree(book/"data",custom/"data")
        shutil.copy(book/"data.json",custom)
        premium = custom/"data/premium.bin"
        (np.fromfile(premium,"<f8")*np.linspace(.975,1.025,23)).tofile(premium)
        funds = custom/"data/fund_sub_ids.bin"
        a = np.fromfile(funds,"<i8").reshape(2,9,order="F")
        a[1,:2] = a[1,1::-1].copy()
        a.flatten(order="F").tofile(funds)
        binary = worker/"cpp/build/va/f64/bin/pilot"
        receipt = json.loads(run(custom,binary,"loop-run","shipped","1","out",
                                 PILOT_DATA=str(custom),PILOT_REPS="1"))
        require(receipt["errors"]["flags"]==0,receipt)
        model = Model(worker,custom)
        ref,disc,_ = model.project(schema,RULES["discrete"]["va"])
        raw = Model(worker,custom,False).project(schema,[])[0]
        checks = {"raw":compare(raw,ref)}
        for name,x in (("va_results.bin",ref),("discrete_shipped.bin",disc)):
            y = np.fromfile(custom/"out"/name,x.dtype).reshape(x.shape)
            checks[name] = compare(x,y)
        require(all(c["status"]=="PASS" for c in checks.values()),checks)
        return dict(worker=digest(binary),premium=digest(premium),funds=digest(funds),checks=checks)


if __name__=="__main__":
    print(json.dumps(sparse()),flush=True)
    print(json.dumps(unseen(Path(sys.argv[1]).resolve())))
