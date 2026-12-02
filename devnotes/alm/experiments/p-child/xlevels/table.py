"""Summarize results/memory/*.json (and any other solve JSON given): one row per run."""
import glob
import json
import sys

files = sys.argv[1:] or sorted(glob.glob('results/memory/*.json'))
print('%-34s %6s %7s %7s %7s %9s %9s %8s  %s' % ('run', 'trials', 'peakMB', 'endMB', 'loadMB',
      'maxArrMB', 'endArrMB', 'time_s', 'retained / inspect'))
for f in files:
    d = json.load(open(f))
    r = d['result']
    mon = r.get('monitor') or []
    maxarr = max((row[3] for row in mon), default=float('nan'))
    ret = {k: v for k, v in r['retained'].items() if k != 'Data'}
    ins = r.get('inspect')
    extra = ''
    if ins:
        extra = ' | inspect: +%.0fMB, arrays %s->%s, %.2fs' % (
            ins['rss_delta_MB'], ins['arrays_alive_before'][0], ins['arrays_alive_after'][0],
            ins['seconds'])
    print('%-34s %6d %7.0f %7.0f %7.0f %9.0f %9.0f %8.2f  %s%s' % (
        f.split('/')[-1][:-5], r['trials'], r['peak_rss'] / 2**20, r['rss_end'] / 2**20,
        r['rss_after_load'] / 2**20, maxarr, r['alive_end'][1] / 2**20, r['total_s'],
        json.dumps(ret, separators=(',', ':')), extra))
