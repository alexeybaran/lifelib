"""Task 1: dv01_sec compiled report timings on this machine, fresh process per run, rounds alternated.

    python bench_dv01.py BUILD_DIR OUT.json --configs direct:1,collect:1,... [--repeats 7] [--pin 0]
Run it with the interpreter the build was made for.  Each run is run_dv01_sec.py's own child
(`--run`), which times the full report after loading the model and the input tables.
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

PROD = Path('/home/user/lifelib/lifelib/libraries/uslib/products/fixed_deferred_annuity')
RUNNER = PROD / 'run_dv01_sec.py'
BOOK = Path('/home/user/alm_build/x-cost/book1050')

ap = argparse.ArgumentParser()
ap.add_argument('build'); ap.add_argument('out')
ap.add_argument('--configs', required=True)
ap.add_argument('--repeats', type=int, default=7)
ap.add_argument('--pin', default=None, help='taskset CPU list for every run')
ap.add_argument('--policies', type=int, default=1050)
ap.add_argument('--quiet-load', type=float, default=None, help='wait until the 1-min load is below this')
ap.add_argument('--max-wait', type=float, default=300.0)
ap.add_argument('--append', action='store_true', help='add rounds to an existing OUT file')
a = ap.parse_args()

if not (BOOK / 'model_point_table_sec.csv').exists():
    sys.path.insert(0, str(PROD))
    import run_dv01_sec
    BOOK.mkdir(parents=True, exist_ok=True)
    run_dv01_sec.write_book(BOOK, a.policies)

configs = [(c.split(':')[0], int(c.split(':')[1])) for c in a.configs.split(',')]
runs = json.loads(Path(a.out).read_text())['runs'] if a.append and Path(a.out).exists() else []
first = 1 + max([r['round'] for r in runs], default=-1)
for rnd in range(first, first + a.repeats):
    for route, workers in configs:
        cmd = [sys.executable, str(RUNNER), '--run', a.build, '--workers', str(workers),
               '--paths', '1', '--years', '2', '--input', str(BOOK)]
        if route == 'collect':
            cmd.append('--collect')
        if a.pin is not None:
            cmd = ['taskset', '-c', a.pin] + cmd
        waited = 0.0
        if a.quiet_load is not None:
            while os.getloadavg()[0] > a.quiet_load and waited < a.max_wait:
                time.sleep(5); waited += 5
        load0 = os.getloadavg()
        t0 = time.perf_counter()
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        _, status, ru = os.wait4(p.pid, 0)
        wall = time.perf_counter() - t0
        out = p.stdout.read(); err = p.stderr.read()
        p.returncode = os.waitstatus_to_exitcode(status)
        if p.returncode:
            print('FAILED', route, workers, err[-2000:], flush=True)
            runs.append({'route': route, 'workers': workers, 'round': rnd, 'failed': err[-2000:]})
            continue
        r = json.loads(out.strip().splitlines()[-1])
        rec = {'route': route, 'workers': workers, 'round': rnd, 'seconds': r['seconds'],
               'policies': r['policies'], 'gil': r['gil'], 'dv01_total': r['dv01_total'],
               'cs01_total': r['cs01_total'], 'process_wall_s': wall,
               'peak_rss_mb': ru.ru_maxrss / 1024, 'cpu_s': ru.ru_utime + ru.ru_stime, 'waited_s': waited, 'load_before': load0, 'load_after': os.getloadavg(),
               'dv01': r['dv01'], 'cs01': r['cs01']}
        runs.append(rec)
        print(route, workers, rnd, r['seconds'], 'gil', r['gil'], 'rss %.0f MB' % rec['peak_rss_mb'],
              'load %.2f' % load0[0], 'cpu %.1f' % rec['cpu_s'], 'waited %d' % waited, flush=True)
        Path(a.out).write_text(json.dumps({'python': sys.version, 'build': a.build, 'pin': a.pin,
                                           'runs': runs}, indent=1))
