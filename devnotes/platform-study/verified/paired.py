"""Equivalent VA CPU controls. One independent process per side per pair."""
import json
from pathlib import Path
import random
import sys
import tempfile
import time
import numpy as np
from experiment import run, require, HERE, digest
from strict.check import compare


def counters():
    f = Path("/sys/fs/cgroup/cpu.stat")
    return dict(line.split() for line in f.read_text().splitlines()) if f.exists() else {}


def main(control, revision):
    rng = random.Random(1984)
    book = HERE.parent/"round2/va-inputs"
    bins = {"published": control/"va/f64/bin/pilot",
            "derived": revision/"cpp/build/va/f64/bin/pilot"}
    timing = np.fromfile(book/"expected_timing.bin","<f8")
    records = []
    ratios = []
    for i in range(5):
        pair = {}
        for label in rng.sample(list(bins),2):
            path = bins[label]
            with tempfile.TemporaryDirectory(dir=HERE/"build") as d:
                dest = Path(d)
                before = counters()
                start = time.perf_counter()
                record = json.loads(run(dest,path,"loop-run","timing","1",dest/"out",
                                        PILOT_DATA=str(book),PILOT_REPS="7"))
                record.update(wall=time.perf_counter()-start,before=before,after=counters(),
                              binary=digest(path),pair=i,label=label)
                values = np.fromfile(dest/"out/va_totals.bin","<f8")
                record["check"] = compare(timing,values)
                require(record["check"]["status"]=="PASS" and record["errors"]["flags"]==0,record)
                pair[label] = float(np.median(record["runs_s"]))
                record.update(median=pair[label],p95=float(np.percentile(record["runs_s"],95)))
                records.append(record)
                print(json.dumps(record),flush=True)
        ratios.append(pair["published"]/pair["derived"])
    samples = np.random.default_rng(1984).choice(ratios,(10000,len(ratios)))
    bounds = np.percentile(np.median(samples,axis=1),[2.5,97.5])
    print(json.dumps(dict(ratios=ratios,median=float(np.median(ratios)),ci=bounds.tolist())))


if __name__=="__main__":
    main(*(Path(x).resolve() for x in sys.argv[1:]))
