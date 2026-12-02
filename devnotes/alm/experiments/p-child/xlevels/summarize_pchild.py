"""Peak RSS (MB) per row of the P-CHILD reruns, labelled by directory.  python summarize_pchild.py"""
import glob
import json

rows = []
for f in sorted(glob.glob('results/*/*.json')):
    d = json.load(open(f))
    r = d.get('result', d)
    if 'peak_rss' not in r:
        continue
    label = f[len('results/'):-len('.json')]
    rows.append((label, r.get('trials', 0), r['peak_rss'] / 2**20, r['rss_end'] / 2**20,
                 r['total_s'], (d.get('meta') or {}).get('loadavg_start', [None])[0]))
print('%-44s %7s %8s %7s %8s %6s' % ('run', 'trials', 'peakMB', 'endMB', 'time_s', 'load'))
for label, n, peak, end, t, load in rows:
    print('%-44s %7s %8.0f %7.0f %8.2f %6s' % (label, n, peak, end, t, load and round(load, 1)))
