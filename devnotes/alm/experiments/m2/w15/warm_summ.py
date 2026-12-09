"""Warm start of the bracket (``batch_w15.py --warm``, an option) against the cold start (W14's
batch record, equal to W15's default): trials, solve seconds and the change of x per valuation.

usage: python warm_summ.py  (reads results/warm_raw.jsonl, tag warm, N 5000) -> results/warm_vs_cold.json
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    rows = [json.loads(x) for x in open(HERE / 'results' / 'warm_raw.jsonl')]
    out = []
    for r in rows:
        if r['tag'] != 'warm':
            continue
        with open(HERE.parent / 'w14' / 'results' / f"alone_raw_{r['wl']}_{r['n']}.jsonl") as f:
            ref = [json.loads(x) for x in f]
        ref = {v['id']: v for v in [x for x in ref if x['tag'] == 'batch'][-1]['valuations']}
        for v in r['valuations']:
            c = ref[v['id']]
            out.append(dict(id=v['id'], n=r['n'], warm=v.get('warm_from') is not None,
                            trials_cold=c['n_trials'], trials_warm=v['n_trials'],
                            solve_cold_s=c['solve_s'], solve_warm_s=v['solve_s'],
                            x_cold=c['x'], x_warm=v['x'], dx=v['x'] - c['x'],
                            rel_dx=(v['x'] - c['x']) / c['x'], equal=v['x_hex'] == c['x_hex'],
                            status=v['status']))
    warm = [o for o in out if o['warm']]
    summ = dict(valuations=len(warm), trials_cold=sum(o['trials_cold'] for o in warm),
                trials_warm=sum(o['trials_warm'] for o in warm),
                max_abs_dx=max(abs(o['dx']) for o in warm),
                max_rel_dx=max(abs(o['rel_dx']) for o in warm),
                bit_equal=sum(o['equal'] for o in warm))
    (HERE / 'results' / 'warm_vs_cold.json').write_text(json.dumps(dict(summary=summ, rows=out), indent=1))
    print(json.dumps(summ))
    for o in warm:
        print(o['id'], o['trials_cold'], '->', o['trials_warm'], f"dx {o['dx']:.3g} rel {o['rel_dx']:.2e}", o['equal'])


if __name__ == '__main__':
    main()
