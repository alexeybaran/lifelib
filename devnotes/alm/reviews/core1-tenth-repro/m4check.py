import sys, subprocess, importlib, os
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE + '/tests'); sys.path.insert(0, CORE)
import almcore_path; almcore_path.setup()
from model import compile as cmp
base = '/home/user/alm_build/rev10-scratch/m4pkgs'
cases = {}
# (a) a module in a nested package, (b) a class defined in a package __init__, (c) a PEP 420
# namespace package (no __init__.py), (d) a symlinked directory on sys.path
os.makedirs(f'{base}/a/outer/inner', exist_ok=True)
open(f'{base}/a/outer/__init__.py', 'w').write('')
open(f'{base}/a/outer/inner/__init__.py', 'w').write('')
open(f'{base}/a/outer/inner/mod.py', 'w').write('class S:\n    kind = "a"\n')
os.makedirs(f'{base}/b/pkgb/sub', exist_ok=True)
open(f'{base}/b/pkgb/__init__.py', 'w').write('')
open(f'{base}/b/pkgb/sub/__init__.py', 'w').write('class S:\n    kind = "b"\n')
os.makedirs(f'{base}/c/nsc/deep', exist_ok=True)
open(f'{base}/c/nsc/deep/mod.py', 'w').write('class S:\n    kind = "c"\n')
os.makedirs(f'{base}/real_d/pkgd', exist_ok=True)
open(f'{base}/real_d/pkgd/__init__.py', 'w').write('')
open(f'{base}/real_d/pkgd/m.py', 'w').write('class S:\n    kind = "d"\n')
if not os.path.exists(f'{base}/link_d'):
    os.symlink(f'{base}/real_d', f'{base}/link_d')
for p, mod in ((f'{base}/a', 'outer.inner.mod'), (f'{base}/b', 'pkgb.sub'), (f'{base}/c', 'nsc.deep.mod'),
               (f'{base}/link_d', 'pkgd.m')):
    sys.path.insert(0, p)
    cls = importlib.import_module(mod).S
    env = cmp.strategy_env({'x': cls})
    env['PYTHONPATH'] += ':' + CORE
    r = subprocess.run([sys.executable, '-c', f'import pickle, {mod} as m; print(pickle.loads(pickle.dumps(m.S)).kind)'],
                       env=env, capture_output=True, text=True, cwd='/')
    print(mod, 'root', env['PYTHONPATH'].split(':')[0], 'rc', r.returncode, r.stdout.strip(), r.stderr.strip()[-200:])
# (e) a class defined in __main__ / interactively
class Local:
    kind = 'local'
try:
    print('__main__ class:', cmp.strategy_env({'l': Local})['PYTHONPATH'].split(':')[0])
except Exception as e:
    print('__main__ class: error', type(e).__name__, e)
