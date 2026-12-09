"""Median and range of 'run' and 'load' per block of a time_runs.sh output file.
usage: stats.py FILE ..."""
import json
import statistics
import sys

for path in sys.argv[1:]:
    blocks = []
    for line in open(path):
        if line.startswith('# config') or (line.startswith('#') and not blocks):
            blocks.append([line.strip(), []])
        elif line.startswith('#'):
            continue
        elif line.strip():
            blocks[-1][1].append(json.loads(line))
    for head, rows in blocks:
        print(path, head)
        for key in ('run', 'load'):
            v = [r[key] for r in rows]
            if v:
                print(f'  {key}: n={len(v)} median {statistics.median(v):.4f} '
                      f'min {min(v):.4f} max {max(v):.4f}')
