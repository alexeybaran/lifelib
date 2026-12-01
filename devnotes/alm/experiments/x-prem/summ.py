import json, sys
for path in sys.argv[1:]:
    for l in open(path):
        d = json.loads(l)
        if 'shape' not in d or d.get('failed'):
            print('FAILED', l[:200]); continue
        print(f"{d['runtime'][:4]} {d['shape']:12s} v{d['variant']} k{d['target']} n{d['n']} w{d['workers']} {'ret' if d['retain'] else '   '} "
              f"{d['per_point_ms_min']:9.2f} ms/pt (med {1000*d['median_s']/max(1,d['n']):.2f}) ev {d['evaluations_mean']:.2f}/{d['evaluations_max']} {d['statuses']} "
              f"items={ {k:v for k,v in d['items_left'].items() if v} } cc={ {k:v for k,v in d['collect_cache_entries'].items() if v} } rss={d['rss_mb_start']:.0f}->{d['rss_mb_after_gc'][-1]:.0f} obj={d.get('live_objects')} load={d['loadavg'][0]:.1f} {d['extra'] if d['extra'] else ''}")
