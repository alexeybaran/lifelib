"""Summaries of the benchmark JSON lines.  usage: python bench/summarize.py KIND FILE..."""
import json
import statistics as st
import sys


def load(files):
    out = []
    for f in files:
        for line in open(f):
            if line.startswith('{'):
                out.append(json.loads(line))
    return out


def w1(rows):
    by = {}
    for d in rows:
        by.setdefault((d['pkg'], d['run']), []).append(d)
    for (pkg, r), ds in sorted(by.items()):
        ph = [d['phases'] for d in ds]
        keys = ('market', 'liabilities', 'opening_R', 'run', 'report', 'total')
        mins = {k: min(p[k] for p in ph) for k in keys}
        meds = {k: st.median(p[k] for p in ph) for k in keys}
        pk = {}
        for p in ph:
            for k, v in p['run_packages'].items():
                pk.setdefault(k, []).append(v)
        s = ds[0]['summary']
        print(f'{pkg} run {r} ({len(ds)} repeats): ' +
              ', '.join(f'{k} {mins[k]:.2f}/{meds[k]:.2f}' for k in keys) + ' s (min/median)')
        print('   run phase by package (median s): ' +
              ', '.join(f'{k} {st.median(v):.2f}' for k, v in sorted(pk.items(), key=lambda x: -st.median(x[1]))[:8]))
        print(f'   live {s["live_min"]}-{s["live_max"]} (median {s["live_median"]:.0f}), created '
              f'{ds[0]["created"]}, offered/decision {ds[0]["offered"]}, decisions {ds[0]["decisions"]}, '
              f'cohorts max {s["cohorts_max"]}, peak RSS {max(d["peak_rss_mb"] for d in ds):.0f} MB, '
              f'id_cash {s["id_cash_max"]:.1e} id_value {s["id_value_max"]:.1e} on {s["balance"]:.3g}')


def parallel(rows):
    base = None
    for d in rows:
        if d['workers'] == 1:
            base = d['seconds']
    for d in rows:
        sp = f', speed-up {base / d["seconds"]:.2f}x' if base else ''
        print(f'{d["pkg"]}: {d["paths"]} paths, {d["workers"]} workers: {d["seconds"]:.2f} s{sp}, '
              f'GIL {d["gil"]}, peak RSS {d["peak_rss_mb"]:.0f} MB, checksum {d["checksum"]:.6e}')


def cohorts(rows):
    for d in rows:
        ph = d['phases']
        print(f'{d["label"]:28s} run {ph["run"]:.2f} s, cohorts max {d["cohorts_max"]}, end '
              f'{d["cohorts_end"]}, live end {d["live_end"]}, value end {d["value_end"]:.6f}, '
              f'peak RSS {d["peak_rss_mb"]:.0f} MB')


if __name__ == '__main__':
    kind = sys.argv[1]
    globals()[kind](load(sys.argv[2:]))
