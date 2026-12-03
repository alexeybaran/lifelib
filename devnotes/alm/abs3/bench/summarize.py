"""Summarise the timed W1 runs of a rerun directory: per file, n repeats, min and median of the
total and of each phase (seconds), the ABS kernels, peak RSS.  usage: python bench/summarize.py DIR"""
import json
import statistics as st
import sys
from pathlib import Path


def load(f):
    return [json.loads(x) for x in open(f) if x.startswith('{')]


def phases(r):
    p = r['phases']
    out = {k: v for k, v in p.items() if isinstance(v, (int, float))}
    if 'total' not in out:
        out['total'] = sum(out.values())
    return out


def main(d):
    rows = []
    for f in sorted(Path(d).glob('w1*_r*.jsonl')):
        rs = load(f)
        if not rs:
            continue
        ph = [phases(r) for r in rs]
        keys = sorted({k for p in ph for k in p})
        s = {k: dict(min=min(p[k] for p in ph if k in p), median=st.median(p[k] for p in ph if k in p))
             for k in keys}
        kern = {}
        for r in rs:
            for k, v in r['phases'].get('abs_kernels', {}).items():
                kern.setdefault(k, []).append(v)
            for k, v in r['phases'].get('run_packages', {}).items():
                kern.setdefault('run.' + k, []).append(v)
        rows.append(dict(file=f.name, n=len(rs), phases=s,
                         kernels_min={k: min(v) for k, v in kern.items()},
                         peak_rss_mb=max(r['peak_rss_mb'] for r in rs),
                         summary=rs[0].get('summary'),
                         abs_value=rs[0].get('abs_value'), deals=rs[0].get('deals'),
                         loans_total=rs[0].get('loans_total')))
    for r in rows:
        p = r['phases']
        print(f"{r['file']}: n={r['n']} total min {p['total']['min']:.2f} median {p['total']['median']:.2f} s; "
              + ', '.join(f"{k} {v['min']:.2f}/{v['median']:.2f}" for k, v in p.items() if k != 'total')
              + f"; peak RSS {r['peak_rss_mb']:.0f} MB")
    Path(d, 'summary.json').write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    main(sys.argv[1])
