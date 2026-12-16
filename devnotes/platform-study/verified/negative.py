"""These are compiler tests. Each must fail before generating a plan."""
from experiment import stage, read, require, HERE
from pathlib import Path
import tempfile
import json
import subprocess
import sys


def reject(label, update, message):
    with tempfile.TemporaryDirectory(dir=HERE/"build") as directory:
        root = Path(directory)
        stage(root,"va","base")
        file = root/"formulas.json"
        src = read(file)
        update(src["Projection"])
        file.write_text(json.dumps(src))
        p = subprocess.run([sys.executable,"-E","-s","derive.py"],cwd=root,
                           capture_output=True,text=True)
        require(p.returncode and message in p.stderr and not (root/"schedule").exists(),p.stderr)
        print(json.dumps(dict(trial=label,error=p.stderr.splitlines()[-1],status="PASS")))


(HERE/"build").mkdir(exist_ok=True)
reject("mutated index",lambda x:x.update(X="def X(t,k): return 100*t+k",
       Y="def Y(t,k):\n v=X(t,k)\n k=1\n return v+X(t,k)"),"reassigned parameter k")
reject("signature",lambda x:x.update(expenses="def expenses(t): return premiums(t,1)"),"arity")
reject("deleted",lambda x:x.pop("premiums"),"unresolved call premiums")
reject("impure",lambda x:x.update(expenses="def expenses(t): return print(t)"),"unresolved call")
reject("blind override",lambda x:x.update(av_pp=x["av_pp"].replace("return total",
       "return total + (1.0 if t == 0 and subaccount_count() == 3 else 0.0)")),"av_pp: adjustment")
