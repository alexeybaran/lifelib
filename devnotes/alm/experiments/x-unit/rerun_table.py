"""Compact table of a JSONL file written by bench.py / bench_cohort.py (rerun.sh, locked runs)."""
import json
import sys

VISITS = {100: 105322, 5000: 5538756, 10000: 11155482, 20000: 22208988}   # results/counts.json


def rows(path):
    return [json.loads(l) for l in open(path) if l.strip()]


def main(path):
    print(f"{'measurement':58s} {'wall min':>9s} {'wall med':>9s} {'CPU min':>9s} {'peakMB':>7s} {'load':>5s}")
    for r in rows(path):
        load = (r.get('lock_load_at_start') or r.get('load_before') or [float('nan')])[0]
        if 'dead_rows' in r:
            for d in r['dead_rows']:
                name = f"{r['rep']} 1 valuation d={r['date']} live={d['live']} dead={d['dead']} ({d['domain']})"
                print(f"{name:58s} {d['min_s']:9.4f} {d['median_s']:9.4f} {d['cpu_min_s']:9.4f} {'':>7s} {load:5.1f}")
            for k, v in r['cohorts'].items():
                if isinstance(v, dict):
                    name = f"{r['rep']} {k} ({r['cohorts']['rows_created']} rows, {r['cohorts']['blocks']} blocks)"
                    print(f"{name:58s} {v['min_s']:9.4f} {v['median_s']:9.4f} {v['cpu_min_s']:9.4f} {'':>7s} {load:5.1f}")
            continue
        if 'error' in r:
            print('ERROR', r.get('_key'), r['error'][-200:])
            continue
        name = f"{r['rep']} {r['runtime']} N={r['n']} {r['what']} w={r['workers']} py{r['python']}"
        if 'seconds' in r:
            print(f"{name + ' [mem]':58s} {r['seconds']:9.4f} {'':>9s} {r['cpu_seconds']:9.4f} "
                  f"{r['peak_rss_mb']:7.0f} {load:5.1f}   retained {r['retained_mb']:.0f} MB")
        else:
            ns = r['cpu_min_s' if r['workers'] == 1 else 'min_s'] / VISITS.get(r['n'], float('nan')) * 1e9
            print(f"{name:58s} {r['min_s']:9.4f} {r['median_s']:9.4f} {r['cpu_min_s']:9.4f} "
                  f"{r['peak_rss_mb']:7.0f} {load:5.1f}   {ns:.1f} ns/flow-date")


if __name__ == '__main__':
    main(sys.argv[1])
