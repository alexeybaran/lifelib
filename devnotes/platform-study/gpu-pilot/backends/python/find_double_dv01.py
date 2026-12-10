"""The smallest double set of DV01 on this back end's CPU loop (precision/find_double_set.py's method, loop form).

    .venv/bin/python find_double_dv01.py REF_F64_OUT WORK [--candidates a,b,...] [--max-size 3] [--book shipped]

REF_F64_OUT: this back end's f64 outputs of the book (loop-run dv01 BOOK 1 f64). Every subset of the candidates is
tried, smallest first and in the candidates' order within a size; all subsets of the first size with a passing
subset are tried, then the search stops. One line of JSON per subset (set, pass, worst values) on stdout and in
WORK/search.jsonl. The double set applies to both levels (the names are shared: the policy level's cells and the
valuation level's cells and Market functions of the same name).
"""
import argparse
import itertools
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CANDIDATES = ['pv_acc', 'mkt_price', 'mkt_rate', 'mkt_base_price', 'net_cf', 'av_pp', 'pols_if_at_BEF_NB',
              'lapse_rate_mth']


def run(cmd, env):
    return subprocess.run([sys.executable, os.path.join(HERE, 'backend.py')] + cmd, env=env, capture_output=True,
                          text=True)


def trial(dbl, ref, work, book):
    env = dict(os.environ, PILOT_DOUBLE=','.join(dbl), PILOT_REPS='1')
    out = os.path.join(work, '+'.join(dbl) or 'none')
    prec = 'mixed' if dbl else 'f32'
    r = run(['loop-build', 'dv01', prec], env)
    if r.returncode:
        return {'double': dbl, 'error': r.stdout[-500:] + r.stderr[-1500:]}
    r = run(['loop-run', 'dv01', book, '1', prec, out], env)
    if r.returncode:
        return {'double': dbl, 'error': r.stdout[-500:] + r.stderr[-1500:]}
    j = os.path.join(out, 'check.json')
    subprocess.run([sys.executable, os.path.join(HERE, '..', 'precision', 'precision_check.py'), 'dv01', ref, out,
                    '--json', j], capture_output=True, text=True)
    t = json.load(open(j))
    return {'double': dbl, 'pass': t['pass'],
            'worst': {k.split(' (')[0]: v['worst'] for k, v in t['tests'].items()}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('ref')
    ap.add_argument('work')
    ap.add_argument('--candidates', default=','.join(CANDIDATES))
    ap.add_argument('--max-size', type=int, default=3)
    ap.add_argument('--book', default='shipped')
    ap.add_argument('--first', default=None, help='a subset to try first (comma-separated); does not stop the search')
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    cands = [c for c in a.candidates.split(',') if c]
    log = open(os.path.join(a.work, 'search.jsonl'), 'a')

    def emit(r):
        print(json.dumps(r), flush=True)
        log.write(json.dumps(r) + '\n')
        log.flush()
        return r
    if a.first:
        emit(trial([x for x in a.first.split(',') if x], a.ref, a.work, a.book))
    if emit(trial([], a.ref, a.work, a.book)).get('pass'):
        return
    for size in range(1, a.max_size + 1):
        found = False
        for sub in itertools.combinations(cands, size):
            found |= bool(emit(trial(list(sub), a.ref, a.work, a.book)).get('pass'))
        if found:
            print(json.dumps({'smallest_size': size}))
            return
    print(json.dumps({'smallest_size': None, 'note': f'no subset of size <= {a.max_size}'}))


if __name__ == '__main__':
    main()
