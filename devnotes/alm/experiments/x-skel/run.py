"""X-SKEL runner: one run of the skeleton in a fresh process, on one runtime.

    python run.py --runtime live     --book shipped --n-open 200 --json out.json
    python run.py --runtime exported --build DIR --book 1050 --n-open 5000 --repeats 7
    python run.py --runtime compiled --build DIR --book 1050 --n-open 5000 --repeats 7

--book shipped: MYGA_US_SEC's 14 model points; --book N: N policies, the seven new-business
twins repeated (dv01_sec's --policies book).  --s: 0 = deterministic forward path, 1 = G2++
path 1.  --repeats: extra recursion-only repeats on a fresh Portfolio item (Cell layer
timing).  Exported/compiled builds are made by build.py.
"""
import argparse
import gc
import importlib
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from skel import driver, kern, replay  # noqa: E402
from skel.model import PRODUCT, SHOCK_STEPS_FILE, TABLES, build_model  # noqa: E402

TWINS = 7


def write_book(folder, policies):
    """dv01_sec's run_dv01_sec.write_book: N copies of the seven new-business twins."""
    import shutil
    folder = Path(folder)
    (folder / SHOCK_STEPS_FILE).parent.mkdir(parents=True, exist_ok=True)
    for table in PRODUCT.glob('*.csv'):
        shutil.copyfile(table, folder / table.name)
    shutil.copyfile(PRODUCT / SHOCK_STEPS_FILE, folder / SHOCK_STEPS_FILE)
    table = pd.read_csv(PRODUCT / 'model_point_table_sec.csv').iloc[:TWINS]
    book = pd.concat([table] * -(-policies // TWINS), ignore_index=True).iloc[:policies]
    book['point_id'] = range(1, len(book) + 1)
    book.to_csv(folder / 'model_point_table_sec.csv', index=False)
    return folder


def input_dir_for(book):
    if book == 'shipped':
        return PRODUCT
    folder = Path('/home/user/alm_build/x-skel/books') / f'twins{int(book)}'
    if not (folder / 'model_point_table_sec.csv').exists():
        write_book(folder, int(book))
    return folder


def load_package(build, package, input_dir, n_open, horizon):
    sys.path.insert(0, str(Path(build).resolve()))
    module = importlib.import_module(package)
    model = module.mx_model
    model.path = Path(input_dir).resolve() / 'model'
    for table in (*TABLES, 'shock_key_months'):
        getattr(model.Data, table)()
    model.ESG.param_table()
    model.ESG.curve_knots()
    model.Assets.n_open = n_open
    if int(model.Portfolio.horizon) != horizon:
        raise SystemExit(f'build horizon {model.Portfolio.horizon} != {horizon}')
    return model


def main(argv):
    p = argparse.ArgumentParser()
    p.add_argument('--runtime', choices=('live', 'exported', 'compiled'), default='live')
    p.add_argument('--build', default='/home/user/alm_build/x-skel/build313')
    p.add_argument('--book', default='shipped')
    p.add_argument('--n-open', type=int, default=200)
    p.add_argument('--s', type=int, default=1)
    p.add_argument('--horizon', type=int, default=495)
    p.add_argument('--repeats', type=int, default=0)
    p.add_argument('--no-replay', action='store_true')
    p.add_argument('--json')
    p.add_argument('--mode', choices=('full', 'bench', 'liabsubset'), default='full',
                   help='full: the whole run; bench: setup (market, liabilities) then only the '
                        'recursion, repeated; liabsubset: liabilities at closes -1, 11, 23 only')
    p.add_argument('--lock', action='store_true',
                   help='take the machine-wide bench lock in-process for the timed section only')
    p.add_argument('--dump-liab', help='write payments and liability values to this pickle')
    p.add_argument('--inject-liab', help='exported only: fill Liabilities caches from a pickle')
    a = p.parse_args(argv)
    sys.setrecursionlimit(20_000)
    import threading
    threading.stack_size(268_435_455)
    result = {'args': vars(a), 'python': sys.version, 'pid': os.getpid(),
              'load_before': os.getloadavg()}
    holder = {}

    def body():
        try:
            holder['r'] = _body(a, result)
        except BaseException as e:   # noqa: BLE001
            import traceback
            holder['e'] = traceback.format_exc()
    th = threading.Thread(target=body)
    th.start()
    th.join()
    if 'e' in holder:
        print(holder['e'], file=sys.stderr)
        sys.exit(1)


def _body(a, result):
    input_dir = input_dir_for(a.book)
    t0 = time.perf_counter()
    if a.runtime == 'live':
        model = build_model(input_dir=input_dir, n_open=a.n_open, horizon=a.horizon)
    else:
        package = 'model' if a.runtime == 'exported' else 'model_cy'
        model = load_package(a.build, package, input_dir, a.n_open, a.horizon)
        if a.runtime == 'compiled':
            classes = importlib.import_module('model_cy._mx_classes')
            assert Path(classes.__file__).suffix == '.so', classes.__file__
    result['load_seconds'] = time.perf_counter() - t0
    result['policies'] = len(model.Actual.point_indices())
    result['rss_after_load_mb'] = driver.rss_mb()

    if a.mode != 'full':
        return _bench(a, model, result)
    split, months = driver.run(model, a.s, kern)
    result['split'] = split
    result['month_seconds'] = months
    result['peak_rss_run_mb'] = driver.peak_rss_mb()
    result['rss_after_run_mb'] = driver.rss_mb()
    result['load_after_run'] = os.getloadavg()

    t0 = time.perf_counter()
    out = driver.outputs(model, a.s)
    result['outputs'] = out
    result['outputs_seconds'] = time.perf_counter() - t0
    inv = driver.inventory_live(model) if a.runtime == 'live' else driver.inventory_exported(model)
    result['inventory'] = {'by_space': inv[0], 'by_cell': inv[1]}
    result['dead_cohorts'] = driver.dead_cohorts(model, a.s)
    gc.collect()
    result['rss_after_outputs_mb'] = driver.rss_mb()

    if not a.no_replay:
        t0 = time.perf_counter()
        log = driver.trade_log(model, a.s)
        result['replay'] = replay.compare(log, out['closing_mv'])
        result['replay_seconds'] = time.perf_counter() - t0
        n_trades = sum(len(v) for v in log['trades'].values())
        result['trade_months'] = len(log['trades'])
        result['trade_cohort_entries'] = n_trades
    if a.repeats:
        result['repeats'] = driver.rerun_recursion(model, a.s, kern, a.repeats)
    try:
        result['release_probe'] = driver.release_probe(model, a.s, a.runtime == 'live')
    except Exception as e:  # noqa: BLE001
        result['release_probe'] = {'error': repr(e)}
    if a.dump_liab:
        dump_liab(model, a.s, a.dump_liab)
    result['peak_rss_end_mb'] = driver.peak_rss_mb()
    result['load_end'] = os.getloadavg()
    if a.json:
        Path(a.json).write_text(json.dumps(result, default=float, indent=1) + '\n')
    s = result['split']
    print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in s.items()
                      if k != 'kernel_timers'}))
    print('identities', out['identities_rel'], 'replay', result.get('replay', {}).get('ok'),
          'peak MB', round(result['peak_rss_end_mb']), 'closing mv', out['closing_mv'])
    return result


LOCKFILE = '/home/user/alm_build/bench.lock'


class Lock:
    """The machine-wide bench lock (the same flock /home/user/alm_build/quiet-run takes)."""
    def __init__(self, on):
        self.on = on

    def __enter__(self):
        import fcntl
        self.t_wait = time.perf_counter()
        if self.on:
            self.f = open(LOCKFILE, 'a')
            fcntl.flock(self.f, fcntl.LOCK_EX)
        self.t_wait = time.perf_counter() - self.t_wait
        self.load = os.getloadavg()
        print(f'[lock] acquired after {self.t_wait:.0f} s, load {self.load}', file=sys.stderr,
              flush=True)
        return self

    def __exit__(self, *exc):
        if self.on:
            import fcntl
            fcntl.flock(self.f, fcntl.LOCK_UN)
            self.f.close()


def dump_liab(model, s, path):
    import pickle
    L = model.Liabilities[s]
    T = int(model.Portfolio.horizon)
    J = len(model.Strategy.key_months())
    data = {'payment': {t: L.payment(t) for t in range(T)},
            'value': {(v, j): L.value(v, j) for v in model.Portfolio.closes
                      for j in range(-1, J)}}
    Path(path).write_bytes(pickle.dumps(data))


def inject_liab(model, s, path):
    """Exported model only: put the dumped values into Liabilities[s]'s dict caches, so a
    recursion benchmark does not have to recompute the liabilities first."""
    import pickle
    data = pickle.loads(Path(path).read_bytes())
    L = model.Liabilities[s]
    L._v_payment.update(data['payment'])
    L._v_value.update(data['value'])


def _bench(a, model, result):
    s = a.s
    T = int(model.Portfolio.horizon)
    closes = tuple(model.Portfolio.closes)
    J = len(model.Strategy.key_months())
    if a.mode == 'liabsubset':
        sub = closes[:3]
        with Lock(a.lock) as lk:
            t0 = time.perf_counter()
            model.Liabilities[s].actual_sums()
            t1 = time.perf_counter()
            for v in sub:
                for j in range(-1, J):
                    model.Liabilities[s].value(v, j)
            t2 = time.perf_counter()
        result.update({'lock_load': lk.load, 'liab_actual': t1 - t0, 'liab_val_subset': t2 - t1,
                       'subset_closes': sub,
                       'values': {f'{v},{j}': model.Liabilities[s].value(v, j)
                                  for v in sub for j in range(-1, J)}})
    else:
        t0 = time.perf_counter()
        if a.inject_liab:
            inject_liab(model, s, a.inject_liab)
        P = model.Portfolio[s]
        A = model.Assets[s]
        for t in range(T):
            P.acc(t)
        for x in range(0, T + 1):
            A.curve(x, -1)
        for v in closes:
            for j in range(J):
                A.curve(v + 1, j)
        L = model.Liabilities[s]
        for t in range(T):
            L.payment(t)
        for v in closes:
            for j in range(-1, J):
                L.value(v, j)
        A.opening_book(); A.opening_receipts()
        result['setup_seconds'] = time.perf_counter() - t0
        with Lock(a.lock) as lk:
            kern.reset_timers()
            first = driver.recursion(model, s, kern, per_month=True)
            first['timers'] = {k: list(v) for k, v in kern.TIMERS.items()}
            reps = driver.rerun_recursion(model, s, kern, a.repeats or 7)
        result.update({'lock_load': lk.load, 'first': first, 'repeats': reps,
                       'closing_mv': model.Portfolio[s].market_value(T - 1),
                       'closing_cash': model.Portfolio[s].cash(T - 1),
                       'live_rows': [model.Portfolio[s].live_rows(t) for t in range(T)],
                       'traded': [len(model.Portfolio[s].trades(t)['dq']) for t in range(T)]})
    result['peak_rss_mb'] = driver.peak_rss_mb()
    if a.json:
        Path(a.json).write_text(json.dumps(result, default=float, indent=1) + '\n')
    if a.mode == 'bench':
        import statistics
        cl = [r['cell_layer'] for r in result['repeats']]
        kk = [r['ue_kernels'] + r['strategy_kernels'] for r in result['repeats']]
        print(f"bench {a.runtime} n_open={a.n_open}: recursion first {result['first']['wall']:.3f} s; "
              f"repeats cell layer min {min(cl):.4f} med {statistics.median(cl):.4f} s, "
              f"kernels med {statistics.median(kk):.4f} s; load {result['lock_load']}")
    else:
        print(f"liabsubset {a.runtime}: actual {result['liab_actual']:.2f} s, "
              f"3 closes x {J + 1} curves {result['liab_val_subset']:.2f} s; load {result['lock_load']}")
    return result


if __name__ == '__main__':
    main(sys.argv[1:])
