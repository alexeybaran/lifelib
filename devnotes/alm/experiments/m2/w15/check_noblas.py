"""The kernels without NumPy's bundled OpenBLAS: kbook, kbookb and kreal import and run in plain
order (sequential dots), and with it present they keep NumPy's order (W14's results).

usage: python check_noblas.py [N]
A child process hides the bundled OpenBLAS from the kernels (``glob.glob`` returns no
``libscipy_openblas*.so`` while they import: the lookup ``_ddot_address`` finds nothing, as on a
NumPy built without it), imports nkern.kbook, kbookb and kreal, checks that they report plain
order and that ``kbook.dot2`` is the left-to-right sum, then runs workload A at N instruments.
A second child does the same with OpenBLAS visible; a third imports ``kbookb`` (W6's build,
``setup_w6.py``, in /root/alm_build/m2/w15/native_w6) with OpenBLAS hidden.
-> results/check_noblas.json
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

CHILD = r'''
import glob, json, sys
hide = sys.argv[1] == 'hide'
_glob = glob.glob
if hide:
    glob.glob = lambda p, *a, **k: [] if 'openblas' in p else _glob(p, *a, **k)
sys.path.insert(0, {here!r})
import w15env, w15alm, nhost
nhost.load()
from nkern import kbook, kreal
glob.glob = _glob
a, b = (0.1, 1e16), (0.3, -1.0)
out = dict(kbook_blas=kbook.has_blas(), kreal_plain=kreal.plain(),
           dot2=kbook.dot2(a[0], a[1], b[0], b[1]).hex(),
           plain=(0.0 + a[0] * b[0] + a[1] * b[1]).hex())
import batch_w15
r = batch_w15.main('A', int(sys.argv[2]), 1, None, False, 'noblas' if hide else 'blas', False)
out['A'] = {{v['id']: dict(x=v['x_hex'], status=v['status'], trials=v['n_trials']) for v in r['valuations']}}
print('RESULT ' + json.dumps(out))
'''


W6 = r'''
import glob, json, sys
_glob = glob.glob
glob.glob = lambda p, *a, **k: [] if 'openblas' in p else _glob(p, *a, **k)
sys.path.insert(0, {here!r})
import w15env
sys.path.insert(0, '/root/alm_build/m2/w15/native_w6')
from nkern import kbook, kbookb
print('RESULT ' + json.dumps(dict(kbookb=kbookb.__file__, kbook_blas=kbook.has_blas())))
'''


def child(mode, n):
    if mode == 'w6':
        run = subprocess.run([sys.executable, '-c', W6.format(here=str(HERE))], capture_output=True, text=True, cwd=HERE)
        line = [x for x in run.stdout.splitlines() if x.startswith('RESULT ')]
        return json.loads(line[-1][7:]) if line else dict(error=run.stderr[-1500:])
    run = subprocess.run([sys.executable, '-c', CHILD.format(here=str(HERE)), mode, str(n)],
                         capture_output=True, text=True, cwd=HERE)
    line = [x for x in run.stdout.splitlines() if x.startswith('RESULT ')]
    if run.returncode or not line:
        raise SystemExit(run.stdout[-2000:] + run.stderr[-3000:])
    return json.loads(line[-1][7:])


def main(n):
    hidden, shown, w6 = child('hide', n), child('show', n), child('w6', n)
    ref = {}
    with open(HERE.parent / 'w14' / 'results' / f'alone_raw_A_{n}.jsonl') as f:
        rows = [json.loads(x) for x in f]
    bat = [r for r in rows if r['tag'] == 'batch'][-1]
    ref = {v['id']: v['x_hex'] for v in bat['valuations']}
    out = dict(n=n, hidden=hidden, shown=shown, kbookb_hidden=w6,
               kbookb_imports=w6.get('kbook_blas') is False,
               hidden_plain=(not hidden['kbook_blas'] and hidden['kreal_plain'] == 1
                             and hidden['dot2'] == hidden['plain']),
               hidden_converged=all(v['status'] == 'converged' for v in hidden['A'].values()),
               shown_blas=shown['kbook_blas'] and shown['kreal_plain'] == 0,
               shown_equal_w14=all(shown['A'][k]['x'] == ref[k] for k in ref),
               hidden_differs_from_w14=[k for k in ref if hidden['A'][k]['x'] != ref[k]])
    out['ok'] = out['kbookb_imports'] and out['hidden_plain'] and out['hidden_converged'] and out['shown_blas'] and out['shown_equal_w14']
    (HERE / 'results' / 'check_noblas.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in out if k not in ('hidden', 'shown')}))


if __name__ == '__main__':
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 100)
