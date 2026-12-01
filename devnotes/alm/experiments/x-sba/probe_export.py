"""Minimal reproducers of two export/compile gaps met while building X-SBA.

    /home/user/.venv-alm/bin/python probe_export.py [--compile]

1. modelx export rewrites a keyword-argument NAME that equals a Reference name:
   ``f(x, rtol=rtol)`` is exported as ``self.f(x, self.rtol=self.rtol)`` -> SyntaxError on import.
2. (--compile) modelx-cython types a Cell returning a 2-D float ndarray as
   ``const double[:, :]`` when the model only indexes it; ``X()[u]`` handed to an external
   NumPy function is then a Cython memoryview, not an ndarray, so fancy indexing raises
   TypeError in the compiled model while the export (and the sample run) work.
"""
import json
import pathlib
import shutil
import subprocess
import sys

import numpy as np

OUT = pathlib.Path('/home/user/alm_build/x-sba/probe_export')
HERE = pathlib.Path(__file__).resolve().parent
RESULTS = {}

KERNEL = '''
import numpy as np
def pick(row, idx):
    return float(row[idx].sum())      # fancy indexing: needs an ndarray
def scale(x, rtol=0.0):
    return x * (1.0 + rtol)
'''


def repro_keyword():
    import modelx as mx
    folder = OUT / 'kw'
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / 'kwkern.py').write_text(KERNEL)
    sys.path.insert(0, str(folder))
    import kwkern
    m = mx.new_model('KW')
    s = m.new_space('S')
    s.kwkern = kwkern
    s.rtol = 0.5
    s.new_cells('v', lambda: kwkern.scale(2.0, rtol=rtol))
    live = s.v()
    m.export(folder / 'kw_nomx')
    m.close()
    line = [l.strip() for l in (folder / 'kw_nomx' / '_mx_classes.py').read_text().splitlines()
            if 'scale(' in l]
    try:
        import importlib
        importlib.import_module('kw_nomx')
        RESULTS['keyword_named_like_reference'] = {'live': live, 'export': 'imports'}
    except SyntaxError as e:
        RESULTS['keyword_named_like_reference'] = {
            'live': live, 'exported_line': line, 'error': 'SyntaxError: %s' % e.msg}


SAMPLE = '''
from mv_nomx import mx_model as m
m.S[0].total()
'''


def repro_memoryview(python=sys.executable):
    import modelx as mx
    folder = OUT / 'mv'
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    (folder / 'mvkern.py').write_text(KERNEL)
    sys.path.insert(0, str(folder))
    import mvkern
    m = mx.new_model('MV')
    p = m.new_space('P', formula=lambda k: None)          # the array lives in another Space
    p.np = np
    p.new_cells('mat', lambda: np.arange(12.0).reshape(3, 4) * (k + 1))
    p.new_cells('first', lambda: mat()[0, 0])               # an element use inside the model
    s = m.new_space('S', formula=lambda k: {'refs': {'path': P[k]}})
    s.P, s.path, s.np, s.mvkern = p, None, np, mvkern
    s.new_cells('idx', lambda: np.array([0, 2]))
    s.new_cells('val', lambda u: mvkern.pick(path.mat()[u], idx()))
    s.new_cells('total', lambda: val(0) + val(1) + val(2) + path.first())
    live = s[0].total()
    m.export(folder / 'mv_nomx')
    m.close()
    (folder / 'sample.py').write_text(SAMPLE)
    done = subprocess.run([python, '-m', 'modelx_cython', 'mv_nomx', '--sample', 'sample.py',
                           '--no-spec'], cwd=folder, capture_output=True, text=True)
    rec = {'live': live, 'mx2cy_exit': done.returncode}
    run = subprocess.run([python, '-c', 'from mv_nomx_cy import mx_model as m; print(m.S[0].total())'],
                         cwd=folder, capture_output=True, text=True)
    rec['compiled'] = run.stdout.strip() or run.stderr.strip().splitlines()[-1]
    typed = [l.strip() for l in (folder / 'mv_nomx_cy' / '_mx_classes.py').read_text().splitlines()
             if 'def _f_mat' in l]
    rec['compiled_signature'] = typed
    RESULTS['memoryview_row_to_external'] = rec


if __name__ == '__main__':
    repro_keyword()
    if '--compile' in sys.argv:
        repro_memoryview()
    print(json.dumps(RESULTS, indent=1))
    (HERE / 'results' / 'probe_export.json').write_text(json.dumps(RESULTS, indent=1))
