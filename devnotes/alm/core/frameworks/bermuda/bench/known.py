"""Books with known answers (live modelx, small): the matched book (BEL = its market value =
the closed form, every path, both controls), and the orderings (assets shorter / longer than
the liabilities) with the reason -- the paths' average shift of the 1-year and 10-year spot
rates over the window where the book reinvests (short: months 36-96) or sells (long: months
0-60).  usage: python bench/known.py OUT.json"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / 'tests'))
import fw1_fixture as F  # noqa: E402

import numpy as np  # noqa: E402

from frameworks import bermuda_sba as SBA  # noqa: E402
from frameworks.bermuda import model as FM, run as RUN  # noqa: E402

PATHS = tuple(range(FM.FIRST_ID, FM.FIRST_ID + FM.N_PATHS))


def shifts(window):
    """Average SBA shift (annually compounded spot, 1y and 10y) over months ``window``."""
    yrs = np.arange(*window) / 12.0
    out = {}
    for k, (name, _, _) in enumerate(SBA.SBA_SCENARIOS):
        sh = SBA.shift(k, yrs, np.array([1.0, 10.0]))
        out[name] = (float(sh[:, 0].mean()), float(sh[:, 1].mean()))
    return out


def main(out):
    res = {}
    t0 = time.perf_counter()
    m = F.build('matched', configs_=F.configs('scale') + F.configs('cash'))
    mv, cf = F.matched_mv(m), F.matched_closed_form(m)
    o, _ = RUN.solve_paths(m, PATHS, (0, 1))
    res['matched'] = dict(market_value=mv, closed_form=cf, xtol=m.Path.sba_xtol,
                          rows={k: [(s, FM.PATH_NAMES[s - FM.FIRST_ID], o[s]['sba'][k]['x'],
                                     o[s]['sba'][k]['x'] - mv, o[s]['sba'][k]['status'],
                                     o[s]['sba'][k]['trials']) for s in PATHS]
                                for k, name in ((0, 'scale'), (1, 'cash'))})
    m.close()
    for case, window in (('short', (36, 96)), ('long', (0, 60))):
        m = F.build(case)
        o, _ = RUN.solve_paths(m, PATHS, (0,))
        tab = RUN.bel_table(o)
        sh = shifts(window)
        res[case] = dict(liab0=o[PATHS[0]]['liab0'], bel=tab['bel'], binding=tab['binding'],
                         window=window,
                         rows=[(s, n, x, st, tr, sh[n][0], sh[n][1])
                               for s, n, x, st, tr, _ in tab['rows']])
        m.close()
    res['seconds'] = time.perf_counter() - t0
    json.dump(res, open(out, 'w'), indent=1)
    for case in ('short', 'long'):
        r = res[case]
        print(f"\n{case}: BEL {r['bel']:.4f} (path {r['binding']}), liability value "
              f"{r['liab0']:.4f}; shift averaged over months {r['window']}")
        print('| path | name | required | vs base | 1y shift | 10y shift |')
        print('|---|---|---|---|---|---|')
        base = r['rows'][0][2]
        for s, n, x, st, tr, s1, s10 in sorted(r['rows'], key=lambda q: -q[2]):
            print(f'| {s} | {n} | {x:,.4f} | {x - base:+,.2f} | {s1 * 1e4:+.0f} bp | {s10 * 1e4:+.0f} bp |')
    r = res['matched']
    print(f"\nmatched: market value {r['market_value']!r}, closed form {r['closed_form']!r}")
    for k, rows in r['rows'].items():
        print(k, 'max |x - MV|', max(abs(q[3]) for q in rows), 'trials',
              [q[5] for q in rows], {q[4] for q in rows})


if __name__ == '__main__':
    main(sys.argv[1])
