"""Summarise results/*.json into the tables of REPORT.md (prints Markdown; writes results/summary.json)."""
import glob
import json
import os
import statistics as st

HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, 'results')
SUMMARY = {}


def load(path):
    with open(path) as f:
        return json.load(f)


def grids():
    print('\n### H5/H6 grids (export runtime; per case: 9 paths)\n')
    print('| case | book | bisect trials | fine-grid switches (max) | wide-grid switches (max) | '
          'max (bisect - least grid)/b | Brent min_liq trials (mean/max) | Brent min_dliq trials '
          '(mean/max) | dliq slope L/R (min-max) | secant-from-feasible rel err dliq (max abs) | load |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    out = {}
    for f in sorted(glob.glob(os.path.join(R, 'grid_*.json'))):
        d = load(f)
        case, nb = d['meta']['case'], d['meta']['n_bonds']
        P = d['result']['paths']
        bis = [p['bisect']['nfev'] for p in P]
        fs = [p['fine']['switches'] for p in P]
        ws = [p['wide']['switches'] for p in P]
        miss = []
        for p in P:
            cands = [p['fine']['least_feasible_grid'], p['wide']['least_feasible_grid']]
            g = min(c for c in cands if c is not None)
            miss.append((p['bisect']['x'] - g) / p['bisect']['x'])
        bl = [p['brent_min_liq'].get('nfev') for p in P if 'nfev' in p['brent_min_liq']]
        bd = [p['brent_min_dliq'].get('nfev') for p in P if 'nfev' in p['brent_min_dliq']]
        ratio = [p['linearity']['min_dliq']['slope_left'] / p['linearity']['min_dliq']['slope_right']
                 for p in P]
        sec = [abs(p['linearity']['min_dliq']['rel_err_vs_bisect']) for p in P]
        rec = dict(case=case, n_bonds=nb, bisect=bis, fine_switches=fs, wide_switches=ws,
                   miss=miss, brent_liq=bl, brent_dliq=bd, slope_ratio=ratio, secant_err=sec,
                   load=d['meta']['loadavg_start'][0])
        out['%s_%d' % (case, nb)] = rec
        print('| %s | %d | %s | %d | %d | %.2e | %.1f / %d | %.1f / %d | %.3f-%.3f | %.1e | %.1f |' % (
            case, nb, '/'.join(map(str, sorted(set(bis)))), max(fs), max(ws), max(miss),
            st.mean(bl), max(bl), st.mean(bd), max(bd), min(ratio), max(ratio), max(sec),
            rec['load']))
    SUMMARY['grids'] = out
    # residual shape on path 0 of the 5000 homogeneous case (or the 500 one)
    for name in ('grid_hom_5000.json', 'grid_hom_500.json'):
        f = os.path.join(R, name)
        if os.path.exists(f):
            d = load(f)
            p = d['result']['paths'][0]
            x = p['bisect']['x']
            print('\nResidual shape, %s, path 0 (b* = %.6e):\n' % (name, x))
            print('| b / b* | min_liq | min_dliq | min_cash |')
            print('|---|---|---|---|')
            for b, l, dl, c in p['coarse'][::3]:
                print('| %.3f | %.4e | %.4e | %.3e |' % (b / x, l, dl, c))
            print('\nnear b*:\n\n| b / b* | min_liq | min_dliq |\n|---|---|---|')
            for b, l, dl in p['near'][::4]:
                print('| %.4f | %.4e | %.4e |' % (b / x, l, dl))
            break


def memory():
    print('\n### H7 memory (case cert_kink; fresh process per row)\n')
    print('| runtime | book | mode | trials/path | paths | peak RSS MB | RSS end MB | tracked arrays alive (n, MB) | '
          'Path items | Trial collect results | other retained | run s | load |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|---|')
    rows = []
    for f in sorted(glob.glob(os.path.join(R, 'memory', '*.json'))):
        d = load(f)
        r = d['result']
        ret = r['retained']
        other = {k: v for k, v in ret.items() if k not in ('Data', 'Path', 'Trial')
                 and (v['items'] or v['collect_results'])}
        npaths = len(r['per_path']) if r['mode'] != 'lockstep' else 9
        row = (d['meta']['runtime'], d['meta']['n_bonds'], r['mode'], r['trials_per_path'],
               npaths, r['peak_rss'] / 1e6, r['rss_end'] / 1e6, r['alive_end'][0],
               r['alive_end'][1] / 1e6, ret['Path']['items'], ret['Trial']['collect_results'],
               other, r['run_s'], d['meta']['loadavg_start'][0], r['aborted'])
        rows.append(row)
    rows.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    for row in rows:
        print('| %s | %d | %s | %d | %d | %.0f | %.0f | %d, %.0f | %d | %s | %s | %.1f | %.1f |%s' % (
            row[:9] + (row[9], row[10], json.dumps(row[11]).replace('|', '/'), row[12], row[13],
                       ' aborted: %s' % row[14] if row[14] else '')))
    SUMMARY['memory'] = rows


def timing():
    print('\n### Timing (taskset -c 0; fresh process per repeat)\n')
    tt = {}
    for f in glob.glob(os.path.join(R, 'timing', 'trial_*.json')):
        d = load(f)
        key = (d['meta']['runtime'], d['meta']['case'])
        tt.setdefault(key, []).append(d)
    print('| runtime | case | repeats | trial min ms | trial median ms (median of runs) | '
          'path prep ms (median) | direct-access trial ms (median) | load range |')
    print('|---|---|---|---|---|---|---|---|')
    out = {}
    for key in sorted(tt):
        ds = tt[key]
        mins = [x['result']['trial_min_s'] for x in ds]
        meds = [x['result']['trial_median_s'] for x in ds]
        prep = [x['result']['path_prep_s'] for x in ds]
        dirs = [st.median(x['result']['direct_trial_s']) for x in ds]
        loads = [x['meta']['loadavg_start'][0] for x in ds]
        out['%s_%s' % key] = dict(min=min(mins), median=st.median(meds), prep=st.median(prep))
        print('| %s | %s | %d | %.1f | %.1f | %.0f | %.1f | %.1f-%.1f |' % (
            key[0], key[1], len(ds), 1e3 * min(mins), 1e3 * st.median(meds),
            1e3 * st.median(prep), 1e3 * st.median(dirs), min(loads), max(loads)))
    ss = {}
    for f in glob.glob(os.path.join(R, 'timing', 'solve_*.json')):
        d = load(f)
        key = (d['meta']['runtime'], d['meta']['case'], 'm%d' % int(d['meta']['argv'][d['meta']['argv'].index('--method') + 1]))
        ss.setdefault(key, []).append(d)
    print('\n| runtime | case | method | repeats | trials (9 paths) | total s min / median | '
          'prep s (median) | prep fraction | s per path (median) | ms per trial (median) | load range |')
    print('|---|---|---|---|---|---|---|---|---|---|---|')
    for key in sorted(ss):
        ds = ss[key]
        tot = [x['result']['total_s'] for x in ds]
        prep = [x['result']['prep_s'] for x in ds]
        trials = ds[0]['result']['trials']
        per_trial = [x['result']['solve_s'] / x['result']['trials'] for x in ds]
        loads = [x['meta']['loadavg_start'][0] for x in ds]
        out['solve_%s_%s_%s' % key] = dict(total_min=min(tot), total_median=st.median(tot),
                                           trials=trials)
        print('| %s | %s | %s | %d | %d | %.2f / %.2f | %.2f | %.0f%% | %.2f | %.1f | %.1f-%.1f |' % (
            key[0], key[1], key[2], len(ds), trials, min(tot), st.median(tot), st.median(prep),
            100 * st.median(prep) / st.median(tot), st.median(tot) / 9, 1e3 * st.median(per_trial),
            min(loads), max(loads)))
    SUMMARY['timing'] = out


def oracle():
    print('\n### Independent replay (oracle.py)\n')
    print('| source | strategy | paths | feasible at b* | infeasible at b*(1-1e-6) | max |model-oracle| min_liq / b* |')
    print('|---|---|---|---|---|---|')
    for f in sorted(glob.glob(os.path.join(R, 'oracle_*.json'))):
        d = load(f)
        rows = d['rows']
        diffs = [r['min_liq_diff_rel_to_b'] for r in rows if r['min_liq_diff_rel_to_b'] is not None]
        print('| %s | %d | %d | %d/%d | %d/%d | %.1e |' % (
            os.path.basename(d['source']), d['strategy'], len(rows),
            sum(r['feasible_at_b'] for r in rows), len(rows),
            sum(r['infeasible_below'] for r in rows), len(rows), max(diffs) if diffs else float('nan')))


def requirements():
    print('\n### Per-path requirements b* (bisection, rtol 1e-6, export; units 1e9)\n')
    import sbadata
    names = [x[0] for x in sbadata.SHIFTS]
    print('| case | book | ' + ' | '.join(names) + ' | base | worst (path) |')
    print('|---|---|' + '---|' * len(names) + '---|---|')
    sol = {}
    for f in sorted(glob.glob(os.path.join(R, 'solves', 'solve_export_*.json'))):
        d = load(f)
        case, nb = d['meta']['case'], d['meta']['n_bonds']
        xs = {p['k']: p['x'] for p in d['result']['paths']}
        sol[(case, nb)] = xs
        worst = max(xs, key=xs.get)
        print('| %s | %d | %s | %.6f | %.6f (%s) |' % (
            case, nb, ' | '.join('%.6f' % (xs[k] / 1e9) for k in sorted(xs)), xs[0] / 1e9,
            xs[worst] / 1e9, names[worst]))
    print('\nMonthly vs annual trade/test step (relative change of b*, annual - monthly):\n')
    print('| strategy | book | per path (a..i) | worst-path change |')
    print('|---|---|---|---|')
    for mon, ann in (('cert_kink', 'cert_kink_annual'), ('hom', 'hom_annual')):
        for nb in (500, 5000):
            if (mon, nb) in sol and (ann, nb) in sol:
                a, b = sol[(mon, nb)], sol[(ann, nb)]
                rel = ['%+.2e' % ((b[k] - a[k]) / a[k]) for k in sorted(a)]
                print('| %s | %d | %s | %+.2e |' % (mon, nb, ' '.join(rel),
                                                    (max(b.values()) - max(a.values())) / max(a.values())))
    SUMMARY['requirements'] = {'%s_%d' % k: v for k, v in sol.items()}


if __name__ == '__main__':
    requirements()
    grids()
    memory()
    timing()
    oracle()
    with open(os.path.join(R, 'summary.json'), 'w') as f:
        json.dump(SUMMARY, f, indent=1, default=str)
