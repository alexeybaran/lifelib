"""Repeat run_timing.py in fresh processes and summarise (min, median) per configuration.

    python bench.py --py PY --build DIR --book BOOKDIR --tag NAME --repeats 7 [--workers 1]
                    --config "pershock --shocks S5" [--config ...] --out results/timing_NAME.json

Single-thread runs are pinned with ``taskset -c 0``; multi-worker runs are not pinned."""
import argparse, json, os, statistics, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--py', required=True); p.add_argument('--build', required=True)
    p.add_argument('--book', required=True); p.add_argument('--tag', required=True)
    p.add_argument('--repeats', type=int, default=7); p.add_argument('--workers', type=int, default=1)
    p.add_argument('--closes', type=int, default=42); p.add_argument('--s', type=int, default=1)
    p.add_argument('--config', action='append', required=True); p.add_argument('--out', required=True)
    a = p.parse_args()
    env = {**os.environ, 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
    out = json.loads(Path(a.out).read_text()) if Path(a.out).exists() else {}
    for cfg in a.config:
        runs = []
        for r in range(a.repeats):
            with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as f:
                tmp = f.name
            cmd = ([] if a.workers > 1 else ['taskset', '-c', '0']) + [
                a.py, str(HERE / 'run_timing.py'), '--build', a.build, '--book', a.book,
                '--workers', str(a.workers), '--closes', str(a.closes), '--s', str(a.s),
                '--json', tmp] + cfg.split()
            subprocess.run(cmd, check=True, env=env)
            runs.append(json.loads(Path(tmp).read_text()))
            os.unlink(tmp)
        sw = [x['sweep_s'] for x in runs]
        sums0 = runs[0]['sums']
        same = all(x['sums'] == sums0 for x in runs)
        key = f"{a.tag} | {cfg} | w{a.workers}"
        out[key] = {'config': cfg, 'tag': a.tag, 'build': a.build, 'book': a.book,
                    'workers': a.workers, 'repeats': a.repeats,
                    'sweep_min_s': min(sw), 'sweep_median_s': statistics.median(sw), 'sweeps_s': sw,
                    'actual_median_s': statistics.median(x['actual_s'] for x in runs),
                    'load_median_s': statistics.median(x['load_s'] for x in runs),
                    'peak_rss_mb_max': max(x['peak_rss_mb'] for x in runs),
                    'loadavg_1min': [x['loadavg'][0] for x in runs],
                    'policies': runs[0]['policies'], 'closes': runs[0]['closes'],
                    'curves': runs[0]['curves'], 'valuations': runs[0]['valuations'],
                    'items': runs[0]['items'], 'python': runs[0]['python'], 'gil': runs[0]['gil'],
                    'per_valuation_us_min': 1e6 * min(sw) / runs[0]['valuations'],
                    'sums_identical_across_repeats': same, 'sums': sums0}
        print(f"{key}: min {min(sw):.2f} s, median {statistics.median(sw):.2f} s, "
              f"{out[key]['per_valuation_us_min']:.1f} us/valuation, RSS {out[key]['peak_rss_mb_max']:.0f} MB, "
              f"sums identical {same}", flush=True)
        Path(a.out).write_text(json.dumps(out, indent=1))


if __name__ == '__main__':
    main()
