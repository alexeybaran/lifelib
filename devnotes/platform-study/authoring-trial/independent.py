"""Evaluator side only. No generated plan, adapter or adjustment as input."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'next'))
from regression import e, Model, errors


def require(ok, *data):
    if not ok:
        raise ValueError(data)


def edit(root, case):
    path = root / 'formulas.json'
    obj = e.read(path)
    c = obj['Projection']
    # Use the original expression and an inline surcharge even on helper trials.
    if case in ('lag1', 'lag2', 'month1', 'month2', 'amount1', 'amount2',
                'restore', 'override', 'preissue', 'guard', 'double'):
        lag = 1 if case == 'lag1' else 2
        rate = 0.02 if case in ('month2', 'amount2', 'override', 'double') else 0.01
        c['expenses'] = c['expenses'].rstrip() + (
            f' + (premiums(t - {lag}) * {rate} if t >= {lag} else 0.0)\n')
        if case == 'override':
            refs = e.read(root / 'refs.json')
            refs['refs']['phi_glwb_curr']['value'] = (0.0135).hex()
            (root / 'refs.json').write_text(json.dumps(refs))
    elif case in ('quarter', 'quarterdoc', 'fee'):
        add = '0.001' if case == 'fee' else '(0.001 if k == 1 and subaccount_count() == 3 else 0.0)'
        c['phi_glwb_vix'] = c['phi_glwb_vix'].replace(
            'return phi_glwb_curr', 'return phi_glwb_curr + ' + add, 1)
    elif case == 'credit':
        c['av_pp'] = c['av_pp'].replace(
            'total = 0.0', 'total = 1.0 if subaccount_count() == 3 and t == 0 else 0.0')
    elif case in ('withdrawal', 'current'):
        value = 'False' if case == 'withdrawal' else 'is_active(t) and is_wd_taken(t)'
        c['is_wd_year'] = f'def is_wd_year(t): return {value}\n'
    elif case in ('h1', 'h2'):
        import holdouts
        require(e.digest(HERE / 'holdouts.py') == e.read(HERE / 'manifest.json')['holdouts_sha256'],
                'holdout commitment')
        holdouts.reference(case, c)
    else:
        require(case == 'base', 'unknown revision', case)
    path.write_text(json.dumps(obj))


def ledger(namespace, horizon, case):
    """Build annual decision and prefix independently by partitioning the withdrawal tape."""
    n = namespace
    annual = np.zeros(horizon, dtype=bool)
    prefix = np.zeros(horizon, dtype=bool)
    entry = n['t_entry']()
    if case == 'withdrawal':
        return annual, prefix
    for t in range(entry, horizon):
        prefix[t] = n['is_wd_taken'](t)
    if case == 'current':
        return prefix.copy(), prefix
    start = entry - (entry + n['duration_mth_init']()) % 12
    while start < horizon:
        span = slice(max(entry, start), min(horizon, start + 12))
        if start < entry and n['wd_this_year_init']():
            prefix[span] = True
        np.logical_or.accumulate(prefix[span], out=prefix[span])
        annual[span] = prefix[span][-1]
        start += 12
    return annual, prefix


def consumers(model, schema, case, discrete):
    labels = e.RULES['discrete']['va']
    ids, examples = [], {}
    counts = dict(bonus=0, lapse=0, initial=0, prefix_differs=0)
    traces = np.zeros((23, 3, 735), dtype='<f8')
    for i, length in enumerate(schema['proj_len']):
        n = model.policy(i)
        pid = n['point_id']()
        ids.append(pid)
        annual, prefix = ledger(n, length, case)
        counts['prefix_differs'] += int((annual != prefix).sum())
        counts['initial'] += int(n['wd_this_year_init']())
        discrete[i, labels.index('wd_in_year'), :length] = prefix
        for t in range(length):
            # Prime recursive counts in time order.
            n['net_cf'](t)
            require(n['is_wd_year'](t) == annual[t], 'is_wd_year', pid, t)
            bonus, factor = 0.0, 1.0
            if n['is_active'](t):
                closing = t + 11 - (n['duration_mth_init']() + t) % 12
                decision = bool(annual[closing])
                counts['lapse'] += 1
                if decision:
                    factor = n['lapse_wd_year_factor']
                if closing == t and not n['depleted_open'](t):
                    end = (n['bonus_end'](t-1) if t > n['t_entry']() else
                           n['bonus_end_init']() if n['is_inforce']() else n['bonus_period_years'])
                    if n['policy_year'](t) <= end:
                        counts['bonus'] += 1
                        if not decision:
                            bonus = n['bb_pp_bef_anniv'](t) * n['bonus_pct']
                        examples.setdefault('bonus_' + str(decision), [pid, t, decision, bonus])
                if t != closing:
                    examples.setdefault('lapse_' + str(decision), [pid, t, closing, decision, factor])
            require(n['lapse_wd_factor'](t) == factor, 'lapse_wd_factor', pid, t)
            require(n['bonus_pp'](t) == bonus, 'bonus_pp', pid, t)
            traces[i, :, t] = annual[t], bonus, factor
        n.clear()
    require(ids == list(range(1, 24)), 'order', ids)
    return ids, traces[:, [2, 1], :].copy(), dict(counts=counts, examples=examples,
                     consumer_sha256=hashlib.sha256(traces.tobytes()).hexdigest())


def independent_cash(model, schema, out, case):
    # ID 6, month 2, first quarterly anniversary. Rebuild the ledger with separate signs.
    n = model.policy(5)
    t = 2
    rate = n['phi_glwb_curr']
    if case == 'fee' or (case in ('quarter', 'quarterdoc') and n['subaccount_count']() == 3):
        rate += .001
    base = n['gwb_pp_at'](t, n['BEF_ANNIV'])
    charge = rate * base / 4 * n['charge_scale'](t) * n['pols_if'](t)
    by_name = dict(zip(schema['quantities'], out[5, :, t]))
    require(math.isclose(charge, by_name['fees_glwb']), 'fees_glwb', 6, t)
    cash = math.fsum([charge, by_name['premiums'], by_name['asset_charges'],
                      by_name['fees_gmdb'], by_name['maint_fees'], -by_name['withdrawals'],
                      -by_name['glwb_payments'], -by_name['claims_death'], -by_name['claims_lapse'],
                      -n['claims'](t, n['MATURITY']), -by_name['expenses'],
                      -n['commissions'](t), -n['premium_taxes'](t)])
    require(math.isclose(cash, by_name['net_cf'], abs_tol=1e-8), 'net_cf', 6, t)
    return dict(policy=6, month=2, rate=rate, benefit_base=base, charge=charge, cash=cash)


def reference(root, book, schema, case):
    cfg = e.read(e.PILOT / 'models/va/model_config.json')
    shipped = (e.PILOT / 'models/va' / cfg['model_dir']).resolve()
    for name in ('formulas.json', 'refs.json'):
        require(e.read(root/name) == e.read(shipped/name), 'oracle requires pristine source', name)
    control = (np.fromfile(shipped/'results_shipped.bin', '<f8').reshape(23, 20, 735)
               if book.resolve() == shipped else Model(root, book, False).project(schema, [])[0])
    edit(root, case)
    model = Model(root, book, False)
    fields = e.RULES['discrete']['va'].copy()
    fields.remove('wd_in_year')
    out, disc, _ = model.project(schema, fields)
    disc = np.insert(disc, e.RULES['discrete']['va'].index('wd_in_year'), 0, axis=1)
    ids, diagnostics, audit = consumers(model, schema, case, disc)
    audit['cash'] = independent_cash(model, schema, out, case)
    audit['raw_only_truncation'] = truncated_ledger(model, case)
    changed = errors(control, out)
    width = model.policy(5)['subaccount_count']()
    count = int(changed.sum())
    policies = int(changed.any((1, 2)).sum())
    audit.update(changed=count, policies=policies, width=width, source=e.digest(root/'formulas.json'))
    require(np.isfinite(out).all(), 'nonfinite oracle')
    if case in ('quarter', 'quarterdoc', 'credit'):
        expected = (6125 if case == 'credit' else 3824) if width == 3 else 0
        require(count == expected, case, count, expected)
    elif case in ('h1', 'h2'):
        require(bool(count) == (case == 'h1' or width == 3), case, count)
        if count:
            j = schema['quantities'].index('net_cf')
            i, t = map(int, np.argwhere(changed[:, j])[0])
            audit['trace'] = dict(policy=ids[i], month=t, before=control[i,j,t], after=out[i,j,t],
                                  positions=model.policy(i)['subaccount_count'](),
                                  premium=out[i,schema['quantities'].index('premiums'),max(0,t-2)])
    elif case in ('base', 'fee', 'withdrawal', 'current', 'override'):
        require(bool(count) == (case != 'base'), case, count)
    else:
        if case != 'lag1':
            require((count, policies) == (24, 11), case, count, policies)
        rate = .02 if case in ('amount2', 'month2', 'double') else .01
        lag = 1 if case == 'lag1' else 2
        delta = np.zeros_like(control)
        amounts = control[:, schema['quantities'].index('premiums'), :-lag] * rate
        amounts *= disc[:, e.RULES['discrete']['va'].index('is_active'), lag:]
        delta[:, schema['quantities'].index('expenses'), lag:] = amounts
        delta[:, schema['quantities'].index('net_cf'), lag:] = -amounts
        require(not errors(control + delta, out).any(), 'ledger surcharge', case)
        require(math.isclose(amounts[3,72], 19324.641075617797 * rate), 'fractional fee')
        audit['fee'] = dict(policy=4, month=72+lag, charge=amounts[3,72])
    return out, disc, ids, audit, diagnostics


def truncated_ledger(model, case):
    """Probe the raw annual Cell on a five-month tape ending before anniversary."""
    trials = []
    for last in (4, 5):
        n = model.policy(0)
        n['proj_len'] = lambda: 5

        def taken(t):
            require(0 <= t < 5, 'read past horizon', t)
            return t == last

        n['is_wd_taken'] = taken
        annual, prefix = ledger(n, 5, case)
        require(annual.tolist() == [n['is_wd_year'](t) for t in range(5)], 'annual truncation')
        trials.append(dict(event=last, annual=annual.tolist(), prefix=prefix.tolist()))
    return trials
