"""Reproducer: which collect output declarations get modelx-cython's native (C) accumulation.

Builds a tiny model with one collected Space per output style, exports it, runs mx2cy
--translate-only, and reports whether each translated Space class has a native plan
(`_mx_native_plan = lambda workers: ...NativeCollect(`) or falls back to the Python Accumulator.

usage: python repro_native_layout.py OUTDIR
"""
import re
import subprocess
import sys
from pathlib import Path

import modelx as mx

STYLES = {
    # name: outputs function source (Space formula lambda i, part=0, e=0: None)
    'P_dictcomp': "def _out():\n    return {'individual': {'r': {m: f(m) for m in ms}}}",
    'P_cond_mod': "def _out():\n    return {'individual': {'r': {m: f(m) for m in ms} if part % 2 == 0 else {}}}",
    'P_cond_or': "def _out():\n    return {'individual': {'r': {m: f(m) for m in ms} if part == 0 or part == 2 else {}}}",
    'P_cond_in': "def _out():\n    return {'individual': {'r': {m: f(m) for m in ms} if part in (0, 2) else {}}}",
    'P_arg_call': "def _out():\n    return {'individual': {'v': f(e)}}",
    'P_zero_arg': "def _out():\n    return {'individual': {'v': g()}}",
    'P_two_arg': "def _out():\n    return {'individual': {'k': {q: h(q, 1) for q in ms}}}",
    'P_array': "def _out():\n    return {'individual': {'a': arr()}}",
}


def build(out):
    # set_collect needs a function whose source inspect can read (exec'd functions break export)
    mod = out / 'repro_outputs.py'
    mod.write_text(''.join(src.replace('def _out', f'def {name}') + '\n\n\n' for name, src in STYLES.items()))
    sys.path.insert(0, str(out))
    import repro_outputs
    m = mx.new_model('Repro')
    for name, src in STYLES.items():
        s = m.new_space(name, formula=lambda i, part=0, e=0: None)
        s.ms = (0, 1, 2)
        s.ids = (0, 1, 2, 3)
        s.new_cells('f', lambda m: 1.0 * i + m)
        s.new_cells('g', lambda: f(e))
        s.new_cells('h', lambda m, j: 1.0 * i + m * j)
        s.new_cells('arr', lambda: [f(0), f(1)])
        s.set_collect(over={'i': 'ids'}, outputs=getattr(repro_outputs, name))
    m.export(out / 'repro', locked_spaces=[])
    m.close()
    (out / 'sample.py').write_text(
        'from repro import mx_model\n' + ''.join(
            f'mx_model.{n}.collect(0, 1); mx_model.{n}.collect(2, 1)\n' for n in STYLES))


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    build(out)
    r = subprocess.run([sys.executable, '-m', 'modelx_cython', 'repro', '--sample', 'sample.py',
                        '--no-spec', '--translate-only'], cwd=out, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        sys.exit(1)
    src = (out / 'repro_cy' / '_mx_classes.py').read_text()
    classes = re.split(r'\nclass ', src)
    for name in STYLES:
        body = next((c for c in classes if c.startswith(f'_c_{name}')), '')
        native = 'NativeCollect(' in body
        print(f'{name:12s} native accumulation: {native}   outputs: {STYLES[name].splitlines()[1].strip()}')
