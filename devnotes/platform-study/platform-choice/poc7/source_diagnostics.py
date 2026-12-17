"""Regenerate the direct-CSV diagnostic table from all raw pair records."""
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

import manifest
import performance

HERE = Path(__file__).resolve().parent
KEY = ('route', 'case', 'mode', 'workers')


def key(row):
    return tuple(row[k] for k in KEY)


def inspect(row, spec):
    if any(row[k] != value for k, value in spec.items()):
        raise ValueError('workload mismatch')
    if row['confirmation'] or row['phase'] != 'external-csv-diagnostic':
        raise ValueError('unexpected phase')
    if row['order'] not in ('HF','FH') or spec['workers'] > row['host']['available']:
        raise ValueError('bad order or unavailable worker count')
    proof = row['proof']
    if (any(proof[k] != row[k] for k in KEY[:3]) or proof['checked']['strict_errors']
            or 'model_point_table_sec.csv' not in proof['csv']):
        raise ValueError('missing shipped proof')
    for side, field in [('H','control'),('F','artifact')]:
        record = row[side]
        if (record['artifact'] != proof[field] or record['checked']['output_sha256'] != record['verified_output']
                or record['stamp']['exit'] or record['checked']['values'] != spec['fields'] * {
                    'myga':495,'va':735,'ulsg':757}[spec['product']]):
            raise ValueError('incorrect artifact, output, or dimensions')
    h,f = (performance.passes(row[s]).tolist() for s in 'HF')
    ratios = dict(first=h[0]/f[0], median=median(h)/median(f), best=min(h)/min(f))
    if ratios != row['ratio_h_over_f']:
        raise ValueError('inconsistent ratio')
    return ratios


def render(rows):
    specs = {key(spec):spec for spec in manifest.timing}
    slots = defaultdict(list)
    misses = errors = 0
    for line,row in enumerate(rows,1):
        slot = key(row)
        ratios = inspect(row, specs[slot])
        misses += ratios['best'] < 1
        errors += sum(row[s]['checked']['strict_errors'] for s in 'HF')
        slots[slot].append((line,row,ratios))
    table = ['# CSV performance diagnostics','',
        f'{len(rows)} checked pairs cover {len(slots)} of 90 slots. '
        f'{misses} pairs were below 1.0 on the best warm pass. '
        f'There were {errors} strict aggregate deviations across the timed sides. '
        'All confirmations remain open.','',
        'Each ratio divides control seconds by candidate seconds for the same statistic. '
        'Values above 1 favor the candidate. A dash means no pair. '
        'The first, median and best columns use three synchronized warm passes per side. '
        'Wall time includes fresh process startup, staging and output. '
        'H uses the pinned handover input path and F reads source CSV. '
        'This exploratory order does not form balanced blocks. '
        'See [raw pairs](evidence/csv-pairs.jsonl) for all timings and hashes.','',
        '| Route | Revision | Mode | Workers | Line | Profile | Order | First | Median | Best | H / F wall seconds |',
        '|---|---|---|---:|---:|---|---|---:|---:|---:|---:|']
    for slot in specs:
        left = '| ' + ' | '.join(map(str,slot)) + ' |'
        if slot not in slots:
            table.append(left + " – | – | – | – | – | – | – |")
        for line,row,r in slots.get(slot,[]):
            wall = ' / '.join(f"{row[s]['stamp']['wall_s']:.2f}" for s in 'HF')
            profile = row.get("profile", "dense" if row["route"] == "J" else "default")
            table.append(left+f" {line} | {profile} | {row['order']} | {r['first']:.4f} | {r['median']:.4f} | {r['best']:.4f} | {wall} |")
    return '\n'.join(table)+'\n'


if __name__ == '__main__':
    rows = [json.loads(line) for line in (HERE/'evidence/csv-pairs.jsonl').read_text().splitlines()]
    (HERE/'CSV-PERFORMANCE.md').write_text(render(rows))
