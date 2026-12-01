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


if __name__ == '__main__':
    main(sys.argv[1:])
