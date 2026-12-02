"""Reproducer: in the compiled model, a Cell returning a 2-D float ndarray that another Cell
indexes with [k, w] is typed as a memoryview, and Python callers receive a Cython
`_memoryviewslice` instead of the ndarray (no .sum(), .shape works, np.asarray needed).
X-ABS hit it with Pool.rows(view) (WF.p reads rows[k, w]). Live and export return ndarrays.

usage: python repro_memoryview_return.py BUILD_DIR   (exports, compiles, prints the types)
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

import modelx as mx

out = Path(sys.argv[1])
m = mx.new_model('MV')
s = m.new_space('S', refs={'np': np})
s.new_cells('rows', lambda v: np.arange(6.0 * v).reshape(2, 3 * v))
s.new_cells('p', lambda v, k, w: float(rows(v)[k, w]))
m.export(out / 'mv')
m.close()
(out / 'sample.py').write_text('from mv import mx_model as m\nm.S.p(2, 1, 3); m.S.rows(2)\n')
subprocess.run([sys.executable, '-m', 'modelx_cython', 'mv', '--sample', 'sample.py', '--no-spec'], cwd=out,
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
code = ('import numpy as np\nfrom mv_cy import mx_model as m\nr = m.S.rows(2)\n'
        'print("compiled:", type(r).__name__, "has sum:", hasattr(r, "sum"), "asarray ok:", '
        'np.asarray(r).sum())\n'
        'from mv import mx_model as e\nprint("export:", type(e.S.rows(2)).__name__)\n')
subprocess.run([sys.executable, '-c', code], cwd=out, check=True)
