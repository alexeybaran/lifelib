"""Conservative owned surface including inherited helpers and full host files."""
import ast
import json
from pathlib import Path
import re
root=Path(__file__).resolve().parents[2]
categories={
    "authored": ["end-to-end-trial/py/"+x+".py" for x in ("models","revealed")]+["authoring-trial/py/model.py"],
    "compiler": ["end-to-end-trial/py/compiler.py","authoring-trial/lower.py","verified/derive.py"],
    "inherited scheduler": ["gpu-pilot/looptool/"+x+".py" for x in
                            ("model","schedule","stable_forms","absint","emit_cs","export_schedule")],
    "inherited emitter":["gpu-pilot/backends/reference/precision.py","gpu-pilot/backends/cpp/gen.py"],
    "inherited runtime":["gpu-pilot/backends/cpp/"+x for x in
                         ("pyrt.h","kernel_driver.cuh","host/common.h","host/cudadyn.h","host/json.h","host/pilot.cpp","run.sh")],
    "adapter":["end-to-end-trial/py/"+x+".py" for x in ("run","live","release")],
    "inherited adapter":["verified/oracle.py","verified/experiment.py","next/acceptance.py","next/regression.py",
                         "authoring-trial/worker.py","authoring-trial/fixtures.py"],
    "removed duplicate":["authoring-trial/py/bind.py"],
    "test":["end-to-end-trial/py/"+x+".py" for x in ("checks","sessions","baseline","type_probe","inventory")],
    "operations":["end-to-end-trial/py/"+x+".sh" for x in ("isolate","replay")],
}
def count(file):
    s=(root/file).read_text()
    result=dict(lines=len(s.splitlines()))
    if file.endswith(".py"):
        nodes=list(ast.walk(ast.parse(s)))
        result.update(functions=sum(isinstance(n,ast.FunctionDef) for n in nodes),
                      branches=sum(isinstance(n,(ast.If,ast.IfExp)) for n in nodes))
    return result
for group,paths in categories.items():
    files={p:count(p) for p in paths}
    print(json.dumps(dict(group=group,lines=sum(x["lines"] for x in files.values()),
                          python_functions=sum(x.get("functions",0) for x in files.values()),files=files)))
