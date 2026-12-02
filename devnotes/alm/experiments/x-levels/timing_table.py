"""min / median total seconds per (runtime, layout, case) from results/timing and results/workers."""
import glob
import json
import re
import statistics
from collections import defaultdict

for d in ('results/timing', 'results/workers'):
    groups = defaultdict(list)
    peaks = defaultdict(list)
    for f in sorted(glob.glob(d + '/*.json')):
        key = re.sub(r'_r\d+\.json$', '', f.split('/')[-1])
        r = json.load(open(f))['result']
        groups[key].append(r['total_s'])
        peaks[key].append(r['peak_rss'] / 2**20)
    print(d)
    for k, v in sorted(groups.items()):
        print('  %-36s n=%d  min %6.2f  median %6.2f s   peak RSS %5.0f MB' % (
            k, len(v), min(v), statistics.median(v), max(peaks[k])))
