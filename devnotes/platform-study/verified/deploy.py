"""Measure the generated state and relocate a CPU executable with a minimal environment."""
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import numpy as np
from experiment import digest, require, run, HERE
from strict.check import compare


def main(worker):
    book = HERE.parent/"round2/va-inputs"
    src = worker/"cpp/build/va/f64/bin"
    with tempfile.TemporaryDirectory(dir=HERE/"build") as directory:
        root = Path(directory)
        (root/"size.cpp").write_text("""
#include <cstdio>
#include "model.h"
int main(){ std::printf("%zu",sizeof(State)); }
""")
        run(root,"g++","-std=gnu++17","-I",src,"size.cpp","-o","size")
        size = int(run(root,"./size"))
        exe = root/"offline"
        shutil.copy(src/"pilot",exe)
        expected = digest(src/"pilot")
        print(json.dumps(dict(state=size,binary=expected,bytes=exe.stat().st_size,
                              dependencies=run(root,"ldd",exe))),flush=True)
        for count in (1,2500,100000):
            require(digest(exe)==expected,"stale worker")
            output = root/str(count)
            # Absolute executable path. No compiler, shell or Python on worker PATH.
            env = dict(PATH="",HOME=directory,PILOT_DATA=str(book),PILOT_REPS="1")
            start = time.perf_counter()
            with (root/"journal").open("w") as stream:
                p = subprocess.Popen([exe,"loop-run",str(count),"1",output],cwd=root,env=env,stdout=stream)
                _,status,usage = os.wait4(p.pid,0)
                p.returncode = os.waitstatus_to_exitcode(status)
            wall = time.perf_counter()-start
            require(p.returncode==0,"worker error")
            receipt = json.loads((root/"journal").read_text())
            require(receipt["errors"]["flags"]==0 and receipt["policies"]==count,receipt)
            original = np.fromfile(book/"results_shipped.bin","<f8").reshape(23,20,735)
            ref = np.zeros((20,735))
            for i in range(count):
                ref += original[i%23]
            actual = np.fromfile(output/f"totals_{count}.bin","<f8").reshape(ref.shape)
            check = compare(ref,actual)
            require(check["status"]=="PASS",check)
            print(json.dumps(dict(check=check,wall_s=wall,peak_kib=usage.ru_maxrss,
                                  cpu_s=usage.ru_utime+usage.ru_stime,receipt=receipt)),flush=True)


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve())
