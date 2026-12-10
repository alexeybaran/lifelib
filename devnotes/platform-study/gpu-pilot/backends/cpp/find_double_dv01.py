"""A smallest double set for DV01 on this back end's CPU loop (analysis tool; Python standard library only).

    python3 find_double_dv01.py WORK [--jobs 4]

precision/find_double_set.py's method (every subset, smallest first) finds nothing up to size 2 here (the
Python-hosted entry's search, results/dv01/double_search_size_le2.jsonl there). Candidates: every floating name
of the valuation level (month cells, constants, keyed and pure functions) and the ESG price table, about 80; every
subset of size 3 and more is out of reach. So:
  1. all candidates double: must pass (else no set exists among them);
  2. necessity: drop each candidate alone from the full set (in parallel); a candidate whose removal fails is
     necessary;
  3. the necessary ones alone; if they fail, greedy: add back, in schedule order, the candidate that most lowers
     the worst ratio (worst / limit) until the set passes;
  4. elimination: try to drop each member in turn, keeping a drop if the set still passes.
The result is minimal: no single member can be dropped. It is not proven minimum. Each trial: PILOT_DOUBLE=set
loop-build dv01 mixed, loop-run dv01 shipped 1, precision_check.py dv01 against the f64 run. One JSON line per
trial in WORK/search.jsonl.
"""
import argparse
import concurrent.futures as cf
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACK = os.path.dirname(HERE)


def candidates():
    S = json.load(open(os.path.join(BACK, 'schedule', 'dv01.json')))
    L = S['levels'][0]['schedule']
    names = [c['name'] for c in L['month']['cells'] if c['type'] == 'f64']
    names += [c['name'] for c in L['constants'] if c['type'] == 'f64' and c['name'] not in names]
    names += [f['name'] for f in L['keyed_functions'] if f['type'] == 'f64']
    names += [f['name'] for f in L['pure_functions'] if f['type'] == 'f64']
    names += ['esg_P']
    return names


def trial(dbl, work, ref, tag):
    d = os.path.join(work, 'b', tag)
    env = dict(os.environ, PILOT_DOUBLE=','.join(dbl) if dbl else ',', PILOT_BUILD_DIR=d, PILOT_REPS='1')
    run = lambda *a: subprocess.run([os.path.join(HERE, 'run.sh')] + list(a), env=env, capture_output=True, text=True)
    out = os.path.join(d, 'out')
    r = run('loop-build', 'dv01', 'mixed')
    if r.returncode:
        return {'double': dbl, 'error': r.stdout[-400:]}
    r = run('loop-run', 'dv01', 'shipped', '1', 'mixed', out)
    if r.returncode:
        return {'double': dbl, 'error': r.stdout[-400:]}
    j = os.path.join(d, 'check.json')
    subprocess.run([sys.executable, os.path.join(BACK, 'precision', 'precision_check.py'), 'dv01', ref, out,
                    '--json', j], capture_output=True, text=True)
    t = json.load(open(j))
    worst = {k.split(' (')[0]: v['worst'] for k, v in t['tests'].items()}
    ratio = max(v['worst'] / v['limit'] for v in t['tests'].values())
    subprocess.run(['rm', '-rf', os.path.join(d, 'dv01')])
    return {'double': dbl, 'size': len(dbl), 'pass': t['pass'], 'ratio': ratio, 'worst': worst}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('work')
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    log = open(os.path.join(work, 'search.jsonl'), 'a')
    n = [0]

    def T(dbl, step):
        n[0] += 1
        r = trial(list(dbl), work, ref, f't{n[0]}')
        r['step'] = step
        log.write(json.dumps(r) + '\n'); log.flush()
        print(json.dumps({k: r.get(k) for k in ('step', 'size', 'pass', 'ratio')}), flush=True)
        return r

    # the f64 reference of this back end
    ref = os.path.join(work, 'ref_f64')
    subprocess.run([os.path.join(HERE, 'run.sh'), 'loop-run', 'dv01', 'shipped', '1', 'f64', ref],
                   capture_output=True, text=True, env=dict(os.environ, PILOT_REPS='1'))
    C = candidates()
    print(json.dumps({'candidates': len(C)}), flush=True)
    full = T(C, 'all-double')
    T([], 'f32')
    if not full.get('pass'):
        print(json.dumps({'result': None, 'note': 'all candidates double does not pass'}))
        return
    # 2. necessity, in parallel
    jobs = []
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for c in C:
            n[0] += 1
            jobs.append((c, ex.submit(trial, [x for x in C if x != c], work, ref, f't{n[0]}')))
        nec = []
        for c, f in jobs:
            r = f.result()
            r['step'] = f'drop {c}'
            log.write(json.dumps(r) + '\n'); log.flush()
            if not r.get('pass'):
                nec.append(c)
    print(json.dumps({'necessary': nec}), flush=True)
    # 3. the necessary ones, then greedy additions
    cur = list(nec)
    r = T(cur, 'necessary only')
    while not r.get('pass'):
        rest = [c for c in C if c not in cur]
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            futs = []
            for c in rest:
                n[0] += 1
                futs.append((c, ex.submit(trial, [x for x in C if x in cur or x == c], work, ref, f't{n[0]}')))
            res = []
            for c, f in futs:
                rr = f.result()
                rr['step'] = f'add {c}'
                log.write(json.dumps(rr) + '\n'); log.flush()
                res.append((not rr.get('pass'), rr.get('ratio', 9e9), c, rr))
        res.sort(key=lambda x: (x[0], x[1]))
        cur = [x for x in C if x in cur or x == res[0][2]]
        r = res[0][3]
        print(json.dumps({'added': res[0][2], 'pass': r.get('pass'), 'ratio': r.get('ratio')}), flush=True)
    # 4. elimination
    for c in list(cur):
        trial_set = [x for x in cur if x != c]
        rr = T(trial_set, f'eliminate {c}')
        if rr.get('pass'):
            cur = trial_set
    final = T(cur, 'final')
    print(json.dumps({'result': cur, 'size': len(cur), 'worst': final.get('worst'), 'ratio': final.get('ratio')}))


if __name__ == '__main__':
    main()
