"""Checked resident VA workflows. These clients are separate from optimized batch builds."""
import argparse
from collections import defaultdict
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
SEED = json.loads((HERE/'freeze.json').read_text())['seed']
BASE = .0125
FEE = .02


def checked(actual, expected):
    a = np.asarray(actual, dtype='<f8')
    e = np.asarray(expected, dtype='<f8')
    if a.shape != e.shape or not np.isfinite(a).all() or not np.isfinite(e).all():
        raise ValueError('invalid shape or nonfinite value')
    wrong = (np.abs(a-e) > 1e-6 + 1e-10*np.abs(e)) | ((e == 0) & (a != 0))
    if wrong.any():
        i = tuple(np.argwhere(wrong)[0])
        raise ValueError(f'first mismatch {i}: got {a[i]}, expected {e[i]}')
    return hashlib.sha256(a.tobytes()).hexdigest()


def ledger(net, premiums, active, rate, lag):
    """Apply the expense edit only on active destination policy-months."""
    if type(lag) is not int or not 1 <= lag < net.shape[1]:
        raise ValueError('bad lag')
    expected = net.copy()
    expected[:, lag:] -= rate * premiums[:, :-lag] * active[:, lag:]
    return expected


def plan(session):
    for j in range(4):
        k = session*4+j
        yield .0131+k*.00001, .0112+k*.000123, 3+k


def scenarios():
    return [.0136+i*.000002 for i in range(100)]


class Oracle:
    def __init__(self, root, sessions, economic):
        sys.path.insert(0, str(STUDY/'verified'))
        from oracle import Model
        book = STUDY/'round2/va-inputs'
        raw = Model(book, book, adjusted=False)
        self.model = raw
        self.ids = list(range(1,24))
        self.i = self.ids.index(6)
        root = root/'gold'
        baseline = self.load(root, 'base-2')
        self.net = baseline['net_cf']
        self.active = baseline['is_active']
        self.premiums = baseline['premiums']
        self.start = self.edited(FEE, 2)
        checked(self.start, self.load(root, 'amount2-2')['net_cf'])
        if raw.refs['phi_glwb_curr'] != BASE:
            raise ValueError('unexpected assumption')
        self.series = {a: self.assumed(a, 735) for j in range(sessions) for a, _, _ in plan(j)}
        checked(self.assumed(BASE, 735), self.start[self.i])
        checked(self.assumed(.0135, 735), self.load(root, 'override-2')['net_cf'][self.i])
        self.use = {a: self.assumed(a, 3)[2] for a in scenarios()} if economic else {}

    def load(self, root, case):
        meta = json.loads((root/(case+'.json')).read_text())
        with np.load(root/(case+'.npz')) as gold:
            for name in ('ids', 'values', 'discrete', 'flags'):
                if hashlib.sha256(gold[name].tobytes()).hexdigest() != meta['digests'][name]:
                    raise ValueError(f'wrong gold {case} {name}')
            if gold['ids'].ravel().tolist() != self.ids or gold['flags'].any():
                raise ValueError(f'wrong IDs or flags {case}')
            data = {n: gold['values'][:, meta['columns'].index(n)] for n in ('net_cf', 'premiums')}
            data['is_active'] = gold['discrete'][:, meta['labels'].index('is_active')]
            if any(a.shape != (23,735) for a in data.values()):
                raise ValueError('wrong VA shape')
            return data

    def edited(self, rate, lag):
        return ledger(self.net, self.premiums, self.active, rate, lag)

    def assumed(self, value, months):
        # The unadjusted raw model has no expense surcharge. Add the ledger term below.
        self.model.refs['phi_glwb_curr'] = value
        ns = self.model.policy(self.i)
        try:
            if ns['point_id']() != 6:
                raise ValueError('changed point ID')
            out = np.zeros(months)
            for t in range(min(ns['proj_len'](), months)):
                out[t] = ns['net_cf'](t)
                if t >= 2 and ns['is_active'](t):
                    out[t] -= FEE * ns['premiums'](t-2)
            return out
        finally:
            ns.clear()


def peak(pid):
    """Largest resident process high-water mark, excluding the client."""
    found = []
    pending = [pid]
    while pending:
        proc = Path('/proc')/str(pending.pop())
        try:
            for line in (proc/'status').read_text().splitlines():
                if line.startswith('VmHWM:'):
                    found.append(int(line.split()[1]))
            pending.extend((proc/'task'/proc.name/'children').read_text().split())
        except FileNotFoundError:
            continue
    return max(found, default=None)


def session(route, index, oracle, stream):
    sys.path.insert(0, str(HERE.parent/'eval'))
    from latency import COMMAND
    start = time.perf_counter()
    with subprocess.Popen(COMMAND[route], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as worker:
        revision = None
        identity = None

        def request(kind, op, expected, arg=None, count=1, origin=None):
            nonlocal revision, identity
            elapsed = []
            for _ in range(count):
                begin = time.perf_counter()
                print(json.dumps(dict(op=op, value=arg)), file=worker.stdin, flush=True)
                reply = json.loads(worker.stdout.readline())
                end = time.perf_counter()
                elapsed.append(end - (begin if origin is None else origin))
                if expected is None:
                    if not reply.get('error') or 'net' in reply:
                        raise ValueError('invalid edit accepted')
                    continue
                if reply['error'] or reply['id'] != 6 or not reply['revision']:
                    raise ValueError(f'invalid reply {reply.get("error")}')
                if identity is None:
                    identity = reply['session']
                if reply['session'] != identity:
                    raise ValueError('worker restart')
                edited = op in ('rate', 'lag', 'assumption')
                if revision and edited == (revision == reply['revision']):
                    raise ValueError(f'wrong revision transition {kind}')
                revision = reply['revision']
                checked(reply['net'], expected[2])
                if op == 'series':
                    checked(reply['series'], expected)
                if op == 'portfolio':
                    ids, rows = zip(*reply['rows'], strict=True)
                    if list(ids) != oracle.ids or any(type(i) is not int for i in ids):
                        raise ValueError('dashboard IDs')
                    checked(rows, dashboard)
            result = dict(route=route, session=index, kind=kind, op=op, arg=arg,
                          revision=revision, worker=identity, seconds=elapsed,
                          peak_kib=peak(worker.pid), status='pass')
            result.update({k: reply[k] for k in ('net','memo','hits','misses','retained') if k in reply})
            if op in ('series','portfolio'):
                data = reply['series'] if op == 'series' else rows
                result.update(values=np.size(data), output=checked(data, expected if op=='series' else dashboard))
            emit(stream, result)
            return end

        one = oracle.start[oracle.i]
        try:
            request('cold', 'query', one, origin=start)
            request('cached', 'query', one, count=1000)
            for a, rate, lag in plan(index):
                request('assumption', 'assumption', oracle.series[a], a)
                request('assumption_series', 'series', oracle.series[a])
                request('restore_assumption', 'assumption', one, BASE)
                changed = oracle.edited(rate, 2)[oracle.i]
                request('helper', 'rate', changed, rate)
                request('helper_series', 'series', changed)
                dashboard = oracle.edited(rate, lag)
                point = dashboard[oracle.i]
                if point[lag] == changed[lag]:
                    raise ValueError('dormant lag edit')
                # The dashboard observation covers the lag edit through the parsed portfolio.
                t = time.perf_counter()
                request('lag', 'lag', point, lag)
                request('dashboard', 'portfolio', point, lag, origin=t)
                request('lag_series', 'series', point)
                request('invalid', 'rate', None, 'incompatible')
                request('rollback', 'query', point)
                request('restore_lag', 'lag', changed, 2)
                request('restore_helper', 'rate', one, FEE)
            if oracle.use:
                for n in (1, 10, 100):
                    rate = .014 + n/100000
                    after = oracle.edited(rate, 2)[oracle.i]
                    offset = (FEE-rate)*oracle.premiums[oracle.i, 0]
                    answers = [(a, [0., 0., oracle.use[a]+offset]) for a in scenarios()[:n]]
                    begin = time.perf_counter()
                    request('use_edit', 'rate', after, rate)
                    for a, expected in answers:
                        end = request('use_input', 'assumption', expected, a)
                    emit(stream, dict(route=route, session=index, kind=f'uses_{n}', status='pass',
                                      seconds=[end-begin], revision=revision, worker=identity, arg=rate))
                    request('restore_input', 'assumption', after, BASE)
                    request('restore_source', 'rate', one, FEE)
        finally:
            worker.stdin.close()
        if worker.wait():
            raise RuntimeError(f'{route} session exited with {worker.returncode}')


def emit(stream, row):
    print(json.dumps(row, sort_keys=True, allow_nan=False), file=stream, flush=True)


def statistics(groups):
    values = np.asarray(groups, dtype=float)
    if values.ndim != 2 or not np.isfinite(values).all() or np.any(values <= 0):
        raise ValueError('invalid latency')
    rng = np.random.default_rng(SEED)
    centers = np.median(values, axis=1)
    draws = rng.choice(centers, size=(10000,len(centers)))
    low, high = np.percentile(np.median(draws, axis=1), [2.5,97.5])
    return dict(observations=values.size, median_s=float(np.median(values)),
                p95_s=float(np.percentile(values,95)), session_medians_s=centers.tolist(),
                median_of_session_medians_s=float(np.median(centers)),
                session_lower_s=float(low), session_upper_s=float(high))


def summarize(path, sessions, routes, economic):
    groups = defaultdict(list)
    for line in path.read_text().splitlines():
        row = json.loads(line)
        if row['status'] != 'pass' or row['route'] not in routes or row['session'] not in range(sessions):
            raise ValueError('failed or unrelated session')
        groups[row['route'], row['kind'], row['session']].append(row)
    counts = dict(cold=1, cached=1000, assumption=4, helper=4, lag=4, dashboard=4,
                  assumption_series=4, restore_assumption=4, helper_series=4, lag_series=4,
                  invalid=4, rollback=4, restore_lag=4, restore_helper=4)
    if economic:
        counts.update(uses_1=1, uses_10=1, uses_100=1, use_edit=3, use_input=111,
                      restore_input=3, restore_source=3)
    result = []
    for r in routes:
        for kind, count in counts.items():
            samples, edits, peaks = [], [], []
            for i in range(sessions):
                rows = groups.pop((r,kind,i), [])
                times = [t for row in rows for t in row['seconds']]
                if len(times) != count or len(rows) != (1 if kind=='cached' else count):
                    raise ValueError(f'incomplete trace {r} {i} {kind}')
                if kind == 'dashboard' and any(x['values'] != 23*735 for x in rows):
                    raise ValueError('incomplete dashboard')
                samples.append(times)
                edits.extend(x['arg'] for x in rows)
                peaks.extend(x['peak_kib'] for x in rows if x.get('peak_kib') is not None)
            if kind in ('helper','assumption','lag','dashboard') and len(set(edits)) != sessions*4:
                raise ValueError(f'repeated {kind} change')
            result.append(dict(route=r, kind=kind, sessions=sessions, peak_kib=max(peaks,default=None),
                               **statistics(samples)))
    if groups:
        raise ValueError('unexpected interaction')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('run','summarize'))
    parser.add_argument('file', type=Path)
    parser.add_argument('--routes', default='PCJ')
    parser.add_argument('--sessions', type=int, default=5)
    parser.add_argument('--economic', action='store_true')
    args = parser.parse_args()
    routes, n = args.routes, args.sessions
    if not (1 <= n <= 29 and routes and len(set(routes)) == len(routes) and set(routes) <= set('PCJ')):
        parser.error('choose distinct routes from PCJ and 1 to 29 sessions')
    if args.action == 'run':
        root = Path(os.environ['RUN']).resolve()
        with Path('/tmp/lifelib-poc7-benchmark.lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            oracle = Oracle(root, n, args.economic)
            with args.file.open('x') as stream:
                for i in range(n):
                    for route in routes[i%len(routes):]+routes[:i%len(routes)]:
                        try:
                            session(route, i, oracle, stream)
                        except Exception as exc:
                            emit(stream, dict(route=route, session=i, status='failed', reason=str(exc)))
                            raise
    print(json.dumps(summarize(args.file,n,routes,args.economic), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
