"""Compare every solve JSON's answers with X-SBA E1 (bit-equality of x and trial counts)."""
import glob
import json
import sys

X = '/home/user/lifelib/devnotes/alm/experiments/x-sba/results/'
REF = {('cert_kink', 0): X + 'solves/solve_export_cert_kink_5000.json',
       ('hom', 2): X + 'rerun/solve_export_hom.json'}
ref = {k: [(p['x'], p['nfev']) for p in json.load(open(f))['result']['paths']] for k, f in REF.items()}
sweep = {}
rows = []
for f in sorted(sys.argv[1:] or glob.glob('results/*/*.json')):
    try:
        d = json.load(open(f))
        argv = d['meta']['argv']
    except Exception:
        continue
    case = argv[argv.index('--case') + 1]
    meth = int(argv[argv.index('--method') + 1])
    r = d['result']['paths']
    if 'reqs' in r[0]:
        got = [(x, None) for x in r[0]['reqs']]
    else:
        got = [(p['x'], p['nfev']) for p in r]
    if (case, meth) in ref:
        want = ref[(case, meth)]
        same_x = all(g[0] == w[0] for g, w in zip(got, want)) and len(got) == len(want)
        same_n = all(g[1] in (None, w[1]) for g, w in zip(got, want))
        rows.append((f, 'x bit-equal' if same_x else 'X DIFFERS', 'nfev equal' if same_n else 'NFEV DIFFERS'))
    else:
        key = (case, meth)
        sweep.setdefault(key, got)
        rows.append((f, 'sweep equal to first' if got == sweep[key] else 'SWEEP DIFFERS', ''))
for r in rows:
    print('%-55s %s %s' % r)
