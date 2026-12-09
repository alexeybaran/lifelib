"""Summarise a callgrind profile of the monthly region (W6 ``cg_run.py``; N2's script with the
plan's wider "no Python" list (section 7) and W6's Cell and kernel names).

usage: python cgparts.py FILE [FILE_BASE]   (FILE_BASE: subtract that profile, e.g. the first run)
Prints JSON: total Ir; self Ir by object; calls to the Python C-API by callee (every caller);
the counts the "no Python" test asks for; self Ir by Cell (compiled formula + cache wrapper,
by Cell name) and by kernel function.
"""
import collections as C
import json
import re
import sys

NAME_RE = re.compile(r'\((\d+)\)(?: (.*))?')
CELL_RE = re.compile(r'__pyx_(?:f|pw|pf)_\d+W6(?:KP|K|CT|C)_nomx_cy_\d+_mx_classes_\d+_c_Run_(?:\d+)?_?(?:f_)?([A-Za-z0-9_]+?)(?:_inbounds)?$')
KERN_RE = re.compile(r'__pyx_f_\d+nkern_\d+kbookb?_(?:\d+[A-Za-z]+_)?([A-Za-z0-9_]+)$')
WATCH = ('PyObject_Call', 'PyObject_Vectorcall', '_PyObject_Call', '_PyObject_Vectorcall',
         'PyNumber_', 'PyFloat_FromDouble', 'PyLong_From', '_PyEval_EvalFrameDefault',
         'PyTuple_New', 'PyDict_', '_PyDict_', '_Py_dict_lookup', 'PyErr_Occurred',
         '_Py_module_getattro', 'PyObject_GetAttr', '_PyObject_GetAttr', 'PyObject_GenericGetAttr',
         'PyObject_GetBuffer', 'PyMemoryView',
         'rlock_acquire', 'lock_PyThread', 'PyThread_acquire_lock', 'PyMutex_Lock',
         '_PyMutex_LockTimed', 'PyGILState')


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
    self_ob, self_fn, calls_to, fn_ob = C.Counter(), C.Counter(), C.Counter(), {}
    cross = C.Counter()
    callers = C.Counter()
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
                calls_to[cfn] += pending
                if cfn.startswith(WATCH):
                    callers[(cfn, fn)] += pending
                callee_ob = cob or ob
                if 'python3' in (callee_ob or '') and 'python3' not in (ob or ''):
                    cross[cfn] += pending
                pending = None; cob = None
            elif len(parts) > 1:
                self_ob[ob] += int(parts[1]); self_fn[fn] += int(parts[1])
    return self_ob, self_fn, calls_to, cross, fn_ob, callers


def short(o):
    return (o or '?').split('/')[-1]


def main():
    print(json.dumps(summary(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None), indent=1))


def summary(fa, fb=None):
    a = parse(fa)
    b = parse(fb) if fb else None
    def d(i):
        x = C.Counter(a[i])
        if b:
            x.subtract(b[i])
        return x
    self_ob, self_fn, calls_to, cross = d(0), d(1), d(2), d(3)
    fn_ob = a[4]
    tot = sum(self_ob.values())
    out = dict(total_ir=tot,
               by_object={short(o): v for o, v in self_ob.most_common(8) if v},
               python_self_share=sum(v for o, v in self_ob.items() if 'python3' in short(o)) / tot)
    out['watched_calls'] = {f: v for f, v in calls_to.items() if v and f.startswith(WATCH)}
    wc = C.Counter(a[5])
    if b:
        wc.subtract(b[5])
    out['watched_callers'] = {f'{c} <- {f}': v for (c, f), v in wc.items() if v}
    out['cross_into_python'] = dict((f, v) for f, v in cross.most_common(30) if v)
    cells, kern = C.Counter(), C.Counter()
    other = C.Counter()
    for f, v in self_fn.items():
        if not v:
            continue
        m = CELL_RE.match(f)
        if m:
            cells[m.group(1)] += v; continue
        m = KERN_RE.match(f)
        if m:
            kern[m.group(1)] += v; continue
        other[(short(fn_ob.get(f)), f)] += v
    out['cell_self_ir'] = dict(cells.most_common())
    out['kernel_self_ir'] = dict(kern.most_common())
    out['other_self_ir'] = {f'{o}:{f}': v for (o, f), v in other.most_common(25)}
    return out


if __name__ == "__main__":
    main()
