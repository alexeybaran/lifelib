"""Build: export a scoped-call model with the patched modelx, then compile it with
modelx-cython (unmodified, hook version 1).

Run (uses the Cython venv with the patched modelx first on the path):
  cd /home/user/alm_build/p-scope-review/cy && \
  PYTHONPATH=/home/user/alm_build/p-scope/modelx /home/user/.venv-alm/bin/python \
      /home/user/lifelib/devnotes/alm/reviews/p-scope-repro/r07_compiled_build.py
Then run r07_compiled_probe.py the same way.
"""
import pathlib, shutil, subprocess, sys
import modelx as mx

here = pathlib.Path.cwd()
for d in ('scoped_nomx', 'scoped_nomx_cy', 'build'):
    shutil.rmtree(here / d, ignore_errors=True)

m = mx.new_model('Scoped')
Q = m.new_space('Q')
# scoped Cells: keyed by the private Path item
Q.new_cells('level', 'lambda path: 10.0 * path.k')
Trial = m.new_space('Trial', formula='lambda path, x, one: None')
Trial.new_cells('ones', 'lambda: (0,)')
Trial.new_cells('gap', 'lambda: x - path.need()')
Trial.set_collect(over={'one': Trial.ones}, outputs=lambda: {'sum': {'gap': gap()}})
Path = m.new_space('Path', formula='lambda k: None', refs={'Trial': Trial, 'Q': Q})
Path.new_cells('ks', 'lambda: tuple(range(1, 6))')
Path.new_cells('need', 'lambda: 100.0 * k')
Path.new_cells('probe', 'lambda: Trial.collect(_space, 50.0).sum.gap')
Path.new_cells('lvl', 'lambda: Q.level(_space)')
Path.set_collect(over={'k': Path.ks}, outputs=lambda: {
    'individual': {'probe': probe(), 'lvl': lvl()}})
live = {k: (r.probe, r.lvl) for k, r in Path.collect().individual.items()}
print('live', live)
m.export(here / 'scoped_nomx')
m.close()
(here / 'sample.py').write_text(
    'from scoped_nomx import mx_model as m\n'
    'm.Path.collect()\n'
    'for k in range(1, 6):\n    m.Path[k].collect_outputs()\n', encoding='utf-8')
r = subprocess.run([sys.executable, '-m', 'modelx_cython', 'scoped_nomx', '--sample', 'sample.py',
                    '--no-spec'], cwd=here, capture_output=True, text=True)
print('mx2cy exit', r.returncode)
print(r.stdout[-3000:])
print(r.stderr[-6000:])
