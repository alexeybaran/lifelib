"""Diagnostic-only specialization for the private pooled mx2cy report loop.

Call stage() only after p_wide.turbo_stage, on the candidate's scratch
generator. The generated gather retains the ordinary public calls as a
fallback. No compiled model, memo layout, reset or demand order is changed.
"""
import inspect
import os


def enabled():
    return os.environ.get('POC7_INLINE_GATHER') == '1'


def stage(src, change):
    """Return a diff for the existing source/driver identity receipt."""
    if not enabled():
        return ''
    gen = src / 'gather_gen.py'
    anchor = 'def generate(build, name, results):'
    diff = change(gen, anchor, inspect.getsource(inline_gather) + '\n\n' + anchor)
    return diff + change(gen, '    turbo_gather(build, name, lines)', '''    public = lines.copy()
    turbo_gather(build, name, lines)
    inline_gather(build, name, lines, public)''')


def inline_gather(build, name, lines, public):
    """Inline only verified one-dimensional numeric cache wrappers."""
    import ast
    from pathlib import Path
    import re

    loop = '    for t in range(n):'
    end = '    return n'
    guard = '    if type(p) is not _c_Projection or p._mx_spaces or p._mx_itemspaces or p._mx_cells:'
    if (lines.count(loop) != 1 or public.count(loop) != 1 or
            lines[-1] != end or public[-1] != end or lines.count(guard) != 1 or
            lines.index(guard) >= lines.index(loop)):
        raise ValueError('unknown pooled gather')
    start = lines.index(loop)
    original = public[public.index(loop):-1]
    # Even the hit path must go through the public method for an unfamiliar
    # wrapper. Use the calls from before turbo_gather rewrote dense hits.
    lines[start:-1] = original
    folder = Path(build) / (name + '_nomx_cy')
    py = folder / '_mx_classes.py'
    pxd = folder / '_mx_classes.pxd'
    if not py.is_file() or not pxd.is_file():
        return 0
    declarations = pxd.read_text()
    marker = 'cdef class _c_Projection(_mx_sys.BaseSpace):'
    if declarations.count(marker) != 1:
        return 0
    layout = declarations.split(marker)[1].split('\ncdef class ')[0].splitlines()
    classes = [c for c in ast.parse(py.read_text()).body
               if isinstance(c, ast.ClassDef) and c.name == '_c_Projection']
    if len(classes) != 1:
        return 0
    methods = [f for f in classes[0].body if isinstance(f, ast.FunctionDef)]

    def capacity(cell):
        wrappers = [f for f in methods if f.name == cell]
        if len(wrappers) != 1:
            return None
        flags = [s for s in layout if s.endswith(' _has_' + cell)]
        if len(flags) != 1:
            return None
        match = re.fullmatch(r'    cdef short\[([1-9][0-9]*)\] _has_' + cell, flags[0])
        if not match:
            return None
        size = int(match[1])
        for ctype, annotation in [('double', 'double'), ('long long', 'longlong'), ('bint', 'bint')]:
            required = [f'    cdef {ctype}[{size}] _v_{cell}',
                        f'    cdef {ctype} _f_{cell}(_c_Projection self, long long t)',
                        f'    cpdef {ctype} {cell}(_c_Projection self, long long t)']
            if not all(layout.count(line) == 1 for line in required):
                continue
            # Match the entire method, including decorator, signature, exception
            # branch, and precise order of successful cache publication.
            template = f"""@_mx_cy.ccall
def {cell}(self, t: _mx_cy.longlong) -> _mx_cy.{annotation}:
    if _mx_cy.cast(_mx_cy.ulonglong, t) < {size}:
        if self._has_{cell}[t]:
            return self._v_{cell}[t]
        else:
            val = self._f_{cell}(t)
            self._v_{cell}[t] = val
            self._has_{cell}[t] = True
            return val
    else:
        raise _mx_sys._mx_out_of_range('Projection.{cell}', 't in [0, {size})', ('t',), (t,))
"""
            if ast.dump(wrappers[0]) == ast.dump(ast.parse(template).body[0]):
                return size
        return None

    capacities = []
    body = []
    for line in original[1:]:
        match = re.fullmatch(r'(        out\[[0-9]+, t\] \+= )p\.([a-zA-Z_]\w*)\(t\)', line)
        size = capacity(match[2]) if match else None
        if size is None:
            body.append(line)
            continue
        target, cell = match.groups()
        capacities.append(size)
        body.extend([f'        # inline dense report: {cell}',
                     f'        if not p._has_{cell}[t]:',
                     f'            p._v_{cell}[t] = p._f_{cell}(t)',
                     f'            p._has_{cell}[t] = True',
                     f'{target}p._v_{cell}[t]'])
    if capacities:
        # A long projection still reaches the original bounds exception at
        # the original demand site, after all preceding outputs and effects.
        lines[start:-1] = [f'    if n <= {min(capacities)}:',
                           *['    ' + line for line in [loop, *body]],
                           '    else:', *['    ' + line for line in original]]
    return len(capacities)
