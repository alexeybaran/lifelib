"""Probe: which per-call key ranges keep native collect accumulation (modelx-cython).

X[i, v] is collected over i (v is the other argument, the same for every item of one call).
Variant 'all': keys range(n) (uniform: what X-ABS uses, every item emits every month).
Variant 'arg': keys range(v, n) (uniform within a call, differs between calls).
Variant 'cell': keys range(Y.start(v), n) (Y a locked static Space).
usage: python repro_native_keys.py BUILD_DIR -> prints whether a NativeCollect plan was generated
"""
import subprocess
import sys
from pathlib import Path

import modelx as mx

out = Path(sys.argv[1])
VARIANTS = {
    'all': lambda: {'sum': {'r': {w: f(w) for w in ks}}},
    'arg': lambda: {'sum': {'r': {w: f(w) for w in range(v, n)}}},
    'cell': lambda: {'sum': {'r': {w: f(w) for w in range(Y.start(v), n)}}},
}
for name, outputs in VARIANTS.items():
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    m = mx.new_model('K' + name)
    y = m.new_space('Y')
    y.new_cells('start', lambda v: v)
    x = m.new_space('X', formula=lambda i, v: None,
                    refs={'ids': (0, 1, 2), 'n': 10, 'ks': tuple(range(10)), 'Y': y})
    x.new_cells('f', lambda w: float(i * w + v))
    x.set_collect(over={'i': 'ids'}, outputs=outputs)
    m.export(d / 'pkg', locked_spaces=['Y'])
    m.close()
    (d / 'sample.py').write_text('from pkg import mx_model as m\nm.X.collect(2); m.X.collect(3)\n')
    r = subprocess.run([sys.executable, '-m', 'modelx_cython', 'pkg', '--sample', 'sample.py',
                        '--no-spec'], cwd=d, capture_output=True, text=True)
    src = (d / 'pkg_cy' / '_mx_classes.py').read_text() if r.returncode == 0 else ''
    chk = subprocess.run([sys.executable, '-c', 'from pkg_cy import mx_model as m; '
                          'print(dict(m.X.collect(3).sum.r))'], cwd=d, capture_output=True, text=True)
    print(name, 'build', r.returncode, 'native plan:', 'NativeCollect(' in src,
          'result:', chk.stdout.strip()[:80] or chk.stderr.strip().splitlines()[-1:])
