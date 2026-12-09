"""W15 extrapolation [inferred] (W14's extrap_w14.py on W15's medians: results/summary.json keys
w15:A5000, w15:B5000, w15:C5000; results/par.jsonl tags w15_gil_proc_1 / _4, and w15_ft_thread_1 / _4
reported as the alternative).

Cost model (one core, 5,000 instruments, the simple policy):
- per process: imports + liability package (before the batch) + the book;
- one date (WL-A): base, rate stress (market and liability), asset stress (spread, FX), liability
  stress on the base asset table (lapse); medians of WL-A's kinds;
- forward date v (WL-B): forward base (outer table shared) and forward stress, interpolated
  linearly in v between WL-B's medians at v = 12, 60, 120; beyond 120 the v = 120 cost scaled by
  the remaining months (600 - v) / 480 (the liability runs off, so this is likely high), with the
  forward stress floored at its path item; a forward rate stress adds WL-A's rate-minus-asset
  path-item difference (fixings, receipts and contexts rebuilt);
- W15: the forward rate stress's extra is WL-A's rate-minus-asset wall (path item and the fill an
  asset stress reuses from its base), scaled by the remaining months;
- outer scenario (WL-C): the outer run's median (path item, fill, 600 months), generated outers.
Parallel: the measured throughput gain at 4 workers (processes, GIL build) per core; for 32 and
128 cores that per-core efficiency is assumed, not measured; memory: the shared set-up once per
machine (fork) plus each worker's measured peak above it (par.jsonl, processes at 4 workers).
-> results/extrapolation.json
"""
import json
import statistics as S
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R = HERE / 'results'


def med(d):
    return d['median'] if isinstance(d, dict) else d


def curve(pts, floor):
    """cost(v): linear between the measured dates, scaled by remaining months after the last."""
    pts = sorted(pts)

    def f(v):
        if v <= pts[0][0]:
            return pts[0][1]
        for (v0, c0), (v1, c1) in zip(pts, pts[1:]):
            if v <= v1:
                return c0 + (c1 - c0) * (v - v0) / (v1 - v0)
        vl, cl = pts[-1]
        return max(floor, cl * (600 - v) / (600 - vl))
    return f


def main():
    s = json.loads((R / 'summary.json').read_text())
    A, B, C = s['w15:A5000'], s['w15:B5000'], s['w15:C5000']
    k, kb = A['by_kind'], B['by_kind']
    once = (med(A['before_batch_s']) + med(A['book']['seconds']))
    base = med(k['base']['wall_s']) - med(A['book']['seconds'])
    rate = med(k['rate stress']['wall_s'])
    asset = med(k['asset stress']['wall_s'])
    shared = med(k['shared path (lapse_up)']['wall_s'])
    # W15: an asset stress fills its table from its base's, a rate stress cannot (every row's
    # discounting changes): a forward rate stress costs WL-A's rate-minus-asset wall difference
    # (path item and fill), scaled by the remaining months (600 - v) / 600
    rate_extra = med(k['rate stress']['wall_s']) - med(k['asset stress']['wall_s'])
    fb, fs = defaultdict(list), defaultdict(list)
    for vid, d in B['by_valuation'].items():
        v = int(vid.split(':')[2][1:])
        (fb if vid.endswith(':base') else fs)[v].append(med(d['wall_s']))
    fb_pts = [(v, S.mean(c)) for v, c in fb.items()]
    fs_pts = [(v, S.mean(c)) for v, c in fs.items()]
    fwd_base = curve(fb_pts, 0.0)
    fwd_stress = curve(fs_pts, med(kb['forward stress']['path_item_s']))
    outer = med(C['outer']['wall_s'])
    par = defaultdict(list)
    for line in open(R / 'par.jsonl'):
        r = json.loads(line)
        if r['n'] == 5000 and not r['errors'] and r['all_equal_serial']:
            par[r['tag']].append(r)

    def rate_of(tag):
        return S.median(x['vals_per_s'] for x in par[tag]) if par.get(tag) else None
    r1, r4 = rate_of('w15_gil_proc_1'), rate_of('w15_gil_proc_4')
    t1, t4 = rate_of('w15_ft_thread_1'), rate_of('w15_ft_thread_4')
    eff4_thread = (t4 / t1) / 4 if t1 and t4 else None
    eff4 = (r4 / r1) / 4 if r1 and r4 else None
    mem4 = shared_mb = None
    if par.get('w15_gil_proc_4'):
        mem4 = S.median(max(w['maxrss'] for w in x['worker_mem']) - x['rss_shared_before']
                        for x in par['w15_gil_proc_4']) / 2**20
        shared_mb = S.median(x['rss_shared_before'] for x in par['w15_gil_proc_4']) / 2**20
    out = dict(inputs=dict(once_s=once, base_s=base, rate_stress_s=rate, asset_stress_s=asset,
                           liability_only_s=shared, forward_rate_extra_s=rate_extra,
                           fwd_base_points=fb_pts, fwd_stress_points=fs_pts, outer_s=outer,
                           proc_eff_4=eff4, ft_thread_eff_4=eff4_thread, rates=dict(proc_1=r1, proc_4=r4, ft_thread_1=t1, ft_thread_4=t4), peak_mb_per_worker_above_shared=mem4,
                           shared_setup_mb=shared_mb))
    # 1 + 10 stresses at one date: 4 rate (market and liability), 4 asset-only, 2 liability-only
    one_date = base + 4 * rate + 4 * asset + 2 * shared
    out['one_date_1p10'] = dict(valuations=11, serial_s=once + one_date,
                                composition='base, 4 rate, 4 asset-only, 2 liability-only')
    dates = [12 * i for i in range(1, 31)]

    def outer_cost(nstress, rate_share):
        c = outer
        for v in dates:
            c += fwd_base(v) + nstress * (fwd_stress(v) + rate_share * rate_extra * (600 - v) / 600)
        return c
    rows = []
    for nst, rs, label in ((2, 0.0, '1 + 2 asset stresses (as WL-B)'),
                           (10, 0.4, '1 + 10 stresses (4 rate, 6 asset or liability)')):
        per_outer = outer_cost(nst, rs)
        total = once + 100 * per_outer
        row = dict(case=f'30 annual dates x ({label}) x 100 outer', valuations=30 * (1 + nst) * 100,
                   per_outer_s=per_outer, serial_s=total)
        for cores in (4, 32, 128):
            e = eff4 if eff4 else 0.75
            row[f'wall_{cores}_cores_s'] = total / (cores * e)
            row[f'mem_{cores}_cores_gb'] = ((shared_mb or 400) + (mem4 or 600) * cores) / 1024
        rows.append(row)
        if nst == 10:
            big = dict(row, case=row['case'].replace('x 100 outer', 'x 1,000 outer'),
                       valuations=row['valuations'] * 10, serial_s=once + 1000 * per_outer)
            for cores in (4, 32, 128):
                big[f'wall_{cores}_cores_s'] = big['serial_s'] / (cores * (eff4 or 0.75))
            rows.append(big)
    one = dict(case='1 + 10 stresses at one date', valuations=11, serial_s=once + one_date)
    for cores in (4, 32, 128):
        e = eff4 if eff4 else 0.75
        w = max(once + one_date / (min(cores, 11) * e), once + rate)
        one[f'wall_{cores}_cores_s'] = w
    out['table'] = [one] + rows
    (R / 'extrapolation.json').write_text(json.dumps(out, indent=1))
    for r in out['table']:
        print(json.dumps({k_: (round(v, 1) if isinstance(v, float) else v) for k_, v in r.items()}))
    print(json.dumps({k_: v for k_, v in out['inputs'].items()}, default=str))


if __name__ == '__main__':
    main()
