"""Generated-C audit (copied from X-UNIT): Python-API calls inside the C bodies of compiled formulas.

usage: python audit_c.py BUILD_DIR  ->  prints and writes BUILD_DIR/audit.json
Maps each Cell to its `_mx_dense_formula_N` / `_f_<name>` C function via the translated
_mx_classes.py and counts Python C-API calls in the C body (comment lines excluded).
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

PYAPI = (r'__Pyx_PyObject_\w+|PyObject_\w+|__Pyx_GetModuleGlobal\w*|PyFloat_FromDouble|'
         r'PyNumber_\w+|__Pyx_PyInt_\w+|PyLong_\w+|PyDict_\w+|PyTuple_\w+|PyList_\w+|'
         r'__Pyx_PyFloat_\w+|__Pyx_PyNumber\w+|__Pyx_GetItemInt\w*|__Pyx_PyDict\w*')
NATIVE = r'__pyx_vtab\)->\w+|_mx_math_\w+'


def audit(build):
    pkg = Path(build) / 'model_cy'
    py = (pkg / '_mx_classes.py').read_text()
    src = (pkg / '_mx_classes.c').read_text()
    out = {}
    for cls, cell, target in re.findall(
            r'class (_c_\w+)\b|def _f_(\w+)\(self[^)]*\)[^:]*:\n\s+return (_mx_dense_formula_\d+)\(', py):
        pass
    current = None
    for line in py.splitlines():
        m = re.match(r'class (_c_\w+)\b', line)
        if m:
            current = m.group(1)
        m = re.match(r'\s+def _f_(\w+)\(', line)
        if m:
            name = m.group(1)
        m = re.match(r'\s+return (_mx_dense_formula_\d+|_mx_scalar_formula_\d+)\(', line)
        if m and current:
            out[f'{current}.{name}'] = m.group(1)
    report = {}
    for cell, fn in out.items():
        m = re.search(r'\n(static[^\n;]*__pyx_f_8model_cy_11_mx_classes_' + fn + r'\([^;{]*\)) \{\n', src)
        if not m:
            continue
        body = src[m.end():src.find('\n}\n', m.end())]
        code = '\n'.join(l for l in body.splitlines() if not l.lstrip().startswith('*'))
        report[cell] = {'c_function': fn, 'c_lines': len(code.splitlines()),
                        'python_api_calls': dict(Counter(re.findall(PYAPI, code))),
                        'native_calls': dict(Counter(re.findall(NATIVE, code)))}
    return report


if __name__ == '__main__':
    rep = audit(sys.argv[1])
    for k, v in rep.items():
        print(f"{k:32s} {v['c_function']:24s} pyapi={v['python_api_calls']} native={sorted(v['native_calls'])}")
    (Path(sys.argv[1]) / 'audit.json').write_text(json.dumps(rep, indent=1))
