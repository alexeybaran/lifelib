import sys, subprocess, pickle
CORE = '/home/user/alm_build/review-core1-adv/devnotes/alm/core'
sys.path.insert(0, CORE); sys.path.insert(0, '/home/user/alm_build/rev9-scratch/strats_pkg'); sys.path.insert(0, '/home/user/alm_build/rev9-scratch/strats')
import almcore_path; almcore_path.setup()
from model import compile as cmp
from mypkg.strat import PkgStrategy
import my_strategies as MS
for name, cls in (('top-level module', MS.Barbell), ('module in a package', PkgStrategy)):
    env = cmp.strategy_env({'x': cls})
    blob = pickle.dumps(cls)
    r = subprocess.run([sys.executable, '-c', 'import sys,pickle; sys.path.insert(0, %r); import almcore_path; almcore_path.setup(); pickle.loads(sys.stdin.buffer.read()); print("import ok")' % CORE],
                       input=blob, env=env, capture_output=True, cwd='/tmp')
    print(name, '| PYTHONPATH head:', env.get('PYTHONPATH', '').split(':')[0], '|', (r.stdout.decode().strip() or r.stderr.decode().strip().splitlines()[-1]))
