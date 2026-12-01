"""Reproducer: a parameterised Space the sample never evaluates compiles without its parameter
attributes; using it raises AttributeError (exported Python works).

usage: python repro_untraced_space.py OUTDIR
"""
import subprocess
import sys
from pathlib import Path

import modelx as mx

out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
m = mx.new_model('Untraced')
for name in ('Seen', 'Unseen'):
    s = m.new_space(name, formula=lambda i: None)
    s.new_cells('x', lambda: 2.0 * i)
m.export(out / 'untraced')
m.close()
(out / 'sample.py').write_text('from untraced import mx_model\nmx_model.Seen[1].x()\n')
r = subprocess.run([sys.executable, '-m', 'modelx_cython', 'untraced', '--sample', 'sample.py',
                    '--no-spec'], cwd=out, capture_output=True, text=True)
print('mx2cy returncode', r.returncode)
check = """
import sys; sys.path.insert(0, {out!r})
from untraced import mx_model as py
print('export   Unseen[1].x() =', py.Unseen[1].x())
from untraced_cy import mx_model as cy
print('compiled Seen[1].x()   =', cy.Seen[1].x())
try:
    print('compiled Unseen[1].x() =', cy.Unseen[1].x())
except Exception as e:
    print('compiled Unseen[1].x() raised', type(e).__name__, e)
"""
r = subprocess.run([sys.executable, '-c', check.format(out=str(out))], capture_output=True, text=True)
print(r.stdout, r.stderr[-500:])
