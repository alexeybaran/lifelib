"""Summarise a callgrind region of cg_run.py: the PLAN-M2 section 7 test.

usage: python cgparts.py FILE  -> JSON on stdout
  total_ir, by_object (self Ir), python_self_share;
  watched: calls to the section 7 list -- PyObject_Call*, PyObject_Vectorcall*, PyNumber_*,
    PyFloat_FromDouble, PyLong_From*, PyTuple_New, PyDict_*, _Py_dict_lookup, PyErr_Occurred,
    attribute lookups (_Py_module_getattro, PyObject_GetAttr*, _PyObject_GetAttr*,
    _PyObject_GenericGetAttr*), PyObject_GetBuffer, _PyEval_EvalFrameDefault and lock functions --
    counted at every call site (from any object, the interpreter's own included), with callers;
  into_python: every call from outside libpython into it, by callee (the "any other libpython
    function seen" list) and by (caller, callee);
  cell_self_ir / kernel_self_ir: self Ir by Cell of the compiled model and by kreal function.
"""
import collections as C
import json
import re
import sys

NAME_RE = re.compile(r'\((\d+)\)(?: (.*))?')
CELL_RE = re.compile(r'__pyx_(?:f|pw|pf)_\d+W0_nomx_cy_\d+_mx_classes_\d+_c_(Run|Path)_(?:\d+)?_?(?:f_)?([A-Za-z0-9_]+?)(?:_inbounds)?$')
KERN_RE = re.compile(r'__pyx_f_\d+nkern_\d+kreal_(?:\d+[A-Za-z]+_)?([A-Za-z0-9_]+)$')
WATCH = ('PyObject_Call', '_PyObject_Call', 'PyObject_Vectorcall', '_PyObject_Vectorcall',
         'PyNumber_', 'PyFloat_FromDouble', 'PyLong_From', 'PyTuple_New', 'PyDict_', '_PyDict_',
         '_Py_dict_lookup', 'PyErr_Occurred', '_Py_module_getattro', 'PyObject_GetAttr',
         '_PyObject_GetAttr', '_PyObject_GenericGetAttr', 'PyObject_GenericGetAttr',
         'PyObject_GetBuffer', '_PyEval_EvalFrameDefault', 'rlock_acquire', 'lock_PyThread',
         'PyThread_acquire_lock', 'PyMutex_Lock', '_PyMutex_LockTimed', 'PyGILState',
         '_PyMutex_Lock')


def parse(path):
    names = {}

    def nm(kind, s):
        m = NAME_RE.match(s)
        if not m:
            return s
        i, n = m.groups()
        if n is not None:
            names[(kind, i)] = n
        return names.get((kind, i), i)
    ob = fn = cob = cfn = None
    self_ob, self_fn, fn_ob = C.Counter(), C.Counter(), {}
    watched, wcallers, into, intopairs = C.Counter(), C.Counter(), C.Counter(), C.Counter()
    pending = None
    for line in open(path):
        line = line.rstrip('\n')
        if line.startswith('ob='):
            ob = nm('ob', line[3:]); continue
        if line.startswith(('fl=', 'fi=', 'fe=', 'cfi=', 'cfl=')):
            continue
        if line.startswith('fn='):
            fn = nm('fn', line[3:]); fn_ob[fn] = ob; cob = None; continue
        if line.startswith('cob='):
            cob = nm('ob', line[4:]); continue
        if line.startswith('cfn='):
            cfn = nm('fn', line[4:]); continue
        if line.startswith('calls='):
            pending = int(line[6:].split()[0]); continue
        if line and (line[0].isdigit() or line[0] in '+-*'):
            parts = line.split()
            if pending is not None:
                if cfn.startswith(WATCH):
                    watched[cfn] += pending
                    wcallers[(cfn, fn)] += pending
                callee_ob = cob or ob
                if 'python3' in (callee_ob or '') and 'python3' not in (ob or ''):
                    into[cfn] += pending
                    intopairs[(fn, cfn)] += pending
                pending = None; cob = None
            elif len(parts) > 1:
                self_ob[ob] += int(parts[1]); self_fn[fn] += int(parts[1])
    return self_ob, self_fn, fn_ob, watched, wcallers, into, intopairs


def short(o):
    return (o or '?').split('/')[-1]


def summarise(path):
    self_ob, self_fn, fn_ob, watched, wcallers, into, intopairs = parse(path)
    tot = sum(self_ob.values())
    out = dict(total_ir=tot,
               by_object={short(o): v for o, v in self_ob.most_common(8) if v},
               python_self_share=sum(v for o, v in self_ob.items() if 'python3' in short(o)) / max(tot, 1),
               watched_total=sum(watched.values()),
               watched=dict(watched.most_common()),
               watched_callers={f'{c} <- {f}': v for (c, f), v in wcallers.most_common(40)},
               into_python_total=sum(into.values()),
               into_python=dict(into.most_common(40)),
               into_python_pairs={f'{f} -> {c}': v for (f, c), v in intopairs.most_common(40)})
    cells, kern = C.Counter(), C.Counter()
    for f, v in self_fn.items():
        m = CELL_RE.match(f)
        if m:
            cells[f'{m.group(1)}.{m.group(2)}'] += v
            continue
        m = KERN_RE.match(f)
        if m:
            kern[m.group(1)] += v
    out['cell_self_ir'] = dict(cells.most_common(30))
    out['kernel_self_ir'] = dict(kern.most_common(30))
    return out


if __name__ == '__main__':
    print(json.dumps(summarise(sys.argv[1]), indent=1))
