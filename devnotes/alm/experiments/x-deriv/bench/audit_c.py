"""Generated-C audit (protocol item 6): Python C-API calls in the C bodies of the hot
functions of the compiled leg kernel.  usage: python bench/audit_c.py [BUILD_DIR]"""
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

PYAPI = (r'__Pyx_PyObject_\w+|PyObject_\w+|__Pyx_GetModuleGlobal\w*|PyFloat_FromDouble|'
         r'PyNumber_\w+|__Pyx_PyInt_\w+|PyLong_\w+|PyDict_\w+|PyTuple_\w+|PyList_\w+|'
         r'__Pyx_PyFloat_\w+|__Pyx_PyNumber\w+|__Pyx_GetItemInt\w*|__Pyx_INC_MEMVIEW|'
         r'__Pyx_XCLEAR_MEMVIEW|__PYX_XCLEAR_MEMVIEW|__Pyx_RaiseUnexpectedTypeError|__Pyx_AddTraceback')
FUNCS = ("_logdf", "_df", "_sparse", "_deltas", "leg_value_risk", "leg_value_risk_v1",
         "leg_receipts", "pkg_value_risk")


def audit(build):
    src = (Path(build) / "xd_legkern.c").read_text()
    rep = {}
    for fn in FUNCS:
        m = re.search(r'\nstatic [^\n;]*__pyx_f_10xd_legkern_' + fn + r'\([^;{]*\) \{\n', src)
        if not m:
            rep[fn] = "not found"
            continue
        body = src[m.end():src.find('\n}\n', m.end())]
        code = [l for l in body.splitlines() if not l.lstrip().startswith(('*', '/*'))]
        err = '\n'.join(l for l in code)
        main, _, errpath = err.partition('__pyx_L1_error:')
        rep[fn] = dict(c_lines=len(code), pyapi_main=dict(Counter(re.findall(PYAPI, main))),
                       pyapi_error_path=dict(Counter(re.findall(PYAPI, errpath))),
                       libm=sorted(set(re.findall(r'\b(exp|expm1|log|isnan)\(', main))))
    return rep


if __name__ == "__main__":
    b = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/alm_build/x-deriv/build")
    r = audit(b)
    for k, v in r.items():
        print(k, v)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(r, indent=1))
