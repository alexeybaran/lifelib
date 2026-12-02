"""Independent plain-Python oracle for X-ABS (lists and math only; written separately from the
Cells, the vector model and the kernel). It is also the specification.

LOAN, month w = v0+1 .. 360 from the state at the close of v0 (balance, rate, cumulative
incentive, defaults of months v0-5..v0):
  a_prev = age0 + w - 1, a = a_prev + 1, n_rem = term - a_prev (payments left, this one included)
  rate:    fixed -> cpn0; floating -> at a_prev % rfreq == 0 reset to clip(idx[w-1] + margin,
           floor, cap), else the previous month's rate
  incentive inc = rate - mr[w-1]; cumulative incentive += max(inc, 0) / 12 (burnout state)
  CPR = min(0.95, 6% * min(1, a/30) + 35% / (1 + exp(-(inc - 75bp)/20bp)) * exp(-cuminc_prev/0.03))
  CDR = min(0.5, 0.6% * exp(-(fico-700)/60) * (ltv/0.8)^2 * age(a) * 1.5 [12 months after IO ends])
        age(a) = a/30 below 30, then max(0.4, 1 - 0.6 (a-30)/90)
  SMM, MDR = 1 - (1 - CPR or CDR)^(1/12)
  frac = 0 while a <= io; 1 in the last payment; else r/((1+r)^n_rem - 1), r = rate/12 (1/n_rem if r = 0)
  d = b*MDR; sched = (b-d)*frac; prepay = (b-d-sched)*SMM; b' = b-d-sched-prepay
  interest = (b-d)*rate/12; net interest = interest - (b-d)*sfee/12
  recovery(w) = d(w-6) * (1-sev), loss(w) = d(w-6) * sev, sev = clip(0.10 + 0.6 (ltv-0.5), 0.10, 0.60);
  recoveries due after month 360 are not projected.
WATERFALL: see ``waterfall`` (senior fee, interest A1, A2, M, B with reserve draws, reserve
replenishment and release, principal distribution amount to an OC target that steps down
after month 36 unless a cumulative-loss or OC trigger has failed (sticky), sequential or
pro-rata principal, write-downs B, M, A2, A1, clean-up call below 10% of the cut-off pool).
"""
import math

import absparams as P

ROWS = ('ni', 'pr', 'rc', 'bl', 'ls', 'df')


def _agef(a):
    if a < 30:
        return a / 30.0
    return max(0.4, 1.0 - 0.6 * (a - 30) / 90.0)


def loan_rows(L, v0, state, mr, idx):
    """Rows (dict of 361-lists) of one loan from state = (bal, rate, cuminc, [pend6]) at v0;
    also returns its states at every close v0..360 as {v: (bal, rate, cuminc, pend)}."""
    out = {k: [0.0] * P.NW for k in ROWS}
    bal, rate, cum, pend = state
    hist_d = {}
    for k in range(P.LAG):
        hist_d[v0 - P.LAG + 1 + k] = pend[k]
    sev = min(P.SEV_MAX, max(P.SEV_MIN, P.SEV_A + P.SEV_B * (L['ltv'] - 0.5)))
    out['bl'][v0] = bal
    states = {v0: (bal, rate, cum, list(pend))}
    for w in range(v0 + 1, P.NW):
        a_prev = L['age0'] + w - 1
        a = a_prev + 1
        if L['kind'] == 1 and a_prev % L['rfreq'] == 0:
            rate = min(L['cap'], max(L['floor'], idx[w - 1] + L['margin']))
        elif L['kind'] == 0:
            rate = L['cpn0']
        b = bal
        if b > 0.0 and a_prev < L['term']:
            inc = rate - mr[w - 1]
            turn = P.TURNOVER * min(1.0, a / P.RAMP)
            refi = P.REFI_MAX / (1.0 + math.exp(-(inc - P.REFI_MID) / P.REFI_SLOPE))
            cpr = min(P.CPR_CAP, turn + refi * math.exp(-cum / P.BURN))
            smm = 1.0 - (1.0 - cpr) ** (1.0 / 12.0)
            cum = cum + max(inc, 0.0) / 12.0
            shock = P.IO_SHOCK if (L['io'] > 0 and L['io'] < a <= L['io'] + P.IO_SHOCK_MONTHS) else 1.0
            x = L['ltv'] / P.LTV_REF
            cdr = min(0.5, P.CDR_BASE * math.exp(-(L['fico'] - P.FICO_REF) / P.FICO_SCALE) * x * x
                      * _agef(a) * shock)
            mdr = 1.0 - (1.0 - cdr) ** (1.0 / 12.0)
            n_rem = L['term'] - a_prev
            if a <= L['io']:
                frac = 0.0
            elif n_rem == 1:
                frac = 1.0
            else:
                r = rate / 12.0
                frac = 1.0 / n_rem if r == 0.0 else r / ((1.0 + r) ** n_rem - 1.0)
            d = b * mdr
            perf = b - d
            sched = perf * frac
            prep = (perf - sched) * smm
            bal = perf - sched - prep
            out['ni'][w] = perf * rate / 12.0 - perf * L['sfee'] / 12.0
            out['pr'][w] = sched + prep
            out['df'][w] = d
        else:
            d = 0.0
            bal = 0.0
        hist_d[w] = d
        dl = hist_d.get(w - P.LAG, 0.0)
        out['rc'][w] = dl * (1.0 - sev)
        out['ls'][w] = dl * sev
        out['bl'][w] = bal
        states[w] = (bal, rate, cum, [hist_d.get(w - P.LAG + 1 + k, 0.0) for k in range(P.LAG)])
    return out, states


def pool_rows(loans, v0, states, mr, idx):
    """Pool sums of loan rows; states[i] the state of loan i at v0; returns (rows, loan states)."""
    tot = {k: [0.0] * P.NW for k in ROWS}
    all_states = []
    for L, st in zip(loans, states):
        r, s = loan_rows(L, v0, st, mr, idx)
        for k in ROWS:
            row, t = r[k], tot[k]
            for w in range(P.NW):
                t[w] += row[w]
        all_states.append(s)
    return tot, all_states


def closing_state(P0):
    return {'bal': [P0 * s for s in P.TR_SHARE], 'unpaid': [0.0] * P.N_TR,
            'res': P.RESERVE_PCT * P0, 'failed': False, 'called': False, 'cumloss': 0.0}


def waterfall(rows, v0, st, P0, idx, revolve=0):
    """Tranche cash [j][w], residual [w] and the waterfall state at every close >= v0."""
    bal = list(st['bal']); unpaid = list(st['unpaid']); res = st['res']
    failed, called, cumloss = st['failed'], st['called'], st['cumloss']
    wd_tot = st.get('wd', 0.0)
    cash = [[0.0] * P.NW for _ in range(P.N_TR)]
    resid = [0.0] * P.NW
    states = {v0: dict(st)}
    for w in range(v0 + 1, P.NW):
        if called:
            states[w] = states[w - 1]
            continue
        notes_prev = sum(bal)
        pprev = rows['bl'][w - 1]
        call = notes_prev > 0.0 and pprev < P.CALL_PCT * P0
        fees = min(P.TRUSTEE_FEE / 12.0 * pprev, rows['ni'][w])
        avail = rows['ni'][w] - fees
        r_out = 0.0
        for j in range(P.N_TR):
            cpn = idx[w - 1] + P.TR_COUPON[j] if P.TR_FLOAT[j] else P.TR_COUPON[j]
            due = bal[j] * cpn / 12.0 + unpaid[j]
            pay = min(due, avail)
            avail -= pay
            draw = min(due - pay, res)
            res -= draw
            cash[j][w] += pay + draw
            unpaid[j] = due - pay - draw
        target = min(P.RESERVE_PCT * P0, notes_prev)
        if res < target:
            top = min(target - res, avail)
            res += top
            avail -= top
        elif res > target:
            r_out += res - target
            res = target
        excess = avail
        pc = rows['pr'][w] + rows['rc'][w]
        if w <= revolve:
            pc = 0.0                    # reinvested in new loans
        if call:
            pc += rows['bl'][w] + sum(rows['rc'][w + 1:min(w + P.LAG, P.N_MONTHS) + 1])
        cumloss += rows['ls'][w]
        lim = P.CUMLOSS_LIMIT[0] if w < 60 else (P.CUMLOSS_LIMIT[1] if w < 120 else P.CUMLOSS_LIMIT[2])
        if cumloss > lim * P0 or (notes_prev > 0.0 and pprev < P.OC_TRIGGER * notes_prev):
            failed = True
        stepped = w > P.STEPDOWN and not failed
        if w <= revolve:
            pda = 0.0
        elif call:
            pda = notes_prev
        else:
            toc = max(P.OC_STEP_PCT * rows['bl'][w], P.OC_FLOOR_PCT * P0) if stepped else P.OC_TARGET_PCT * P0
            pda = min(notes_prev, max(0.0, notes_prev - (rows['bl'][w] - toc)))
        use_pc = min(pda, pc)
        use_ex = min(pda - use_pc, excess)
        dist = use_pc + use_ex
        r_out += (pc - use_pc) + (excess - use_ex)
        prin = [0.0] * P.N_TR
        if stepped and not call and notes_prev > 0.0:
            a_amt = dist * (bal[0] + bal[1]) / notes_prev
            prin[0] = min(bal[0], a_amt)
            prin[1] = a_amt - prin[0]
            prin[2] = dist * bal[2] / notes_prev
            prin[3] = dist * bal[3] / notes_prev
        else:
            left = dist
            for j in range(P.N_TR):
                prin[j] = min(bal[j], left)
                left -= prin[j]
        after = [bal[j] - prin[j] for j in range(P.N_TR)]
        coll = 0.0 if call else rows['bl'][w]
        defi = max(0.0, sum(after) - coll)
        for j in (3, 2, 1, 0):
            wd = min(after[j], defi)
            defi -= wd
            wd_tot += wd
            after[j] -= wd
        for j in range(P.N_TR):
            cash[j][w] += prin[j]
        bal = after
        if call or w == P.N_MONTHS:
            r_out += res
            res = 0.0
        if call:
            called = True
        resid[w] = r_out
        states[w] = {'bal': list(bal), 'unpaid': list(unpaid), 'res': res, 'failed': failed,
                     'called': called, 'cumloss': cumloss, 'wd': wd_tot}
    return cash, resid, states


def tranche_values(cash, v0, ldf, P0, bump=0.0):
    out = []
    for j in range(P.N_TR):
        s = P.TR_DSPREAD[j] + bump
        pv = 0.0
        for w in range(v0 + 1, P.NW):
            pv += cash[j][w] * math.exp(ldf[w] - s * (w - v0) / 12.0)
        out.append(pv / (P.TR_SHARE[j] * P0))
    return out


def loans_of(pool):
    n = len(pool['bal0'])
    return [{k: (int(pool[k][i]) if k in ('kind', 'rfreq', 'term', 'age0', 'io') else float(pool[k][i]))
             for k in pool} for i in range(n)]


def run(pool, lnp, dates=(0, 60), shocks=range(-1, P.N_KR)):
    """Everything the parity tests compare: actual rows, tranche cash and residual on the path;
    per (date, shock): pool rows, tranche values (and the spread-bumped values with shock -1)."""
    import market as M
    loans = loans_of(pool)
    P0 = sum(L['bal0'] for L in loans)
    mr, idx, _ = (list(x) for x in M.view(lnp, -1))
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * P.LAG) for L in loans]
    rows, lstates = pool_rows(loans, 0, st0, mr, idx)
    cash, resid, wst = waterfall(rows, 0, closing_state(P0), P0, idx)
    res = {'P0': P0, 'rows': rows, 'cash': cash, 'resid': resid, 'cond': {}}
    for v in dates:
        for sh in shocks:
            cmr, cidx, cldf = (list(x) for x in M.view(lnp, v, sh))
            st = [s[v] for s in lstates]
            crow, _ = pool_rows(loans, v, st, cmr, cidx)
            ccash, cres, _ = waterfall(crow, v, wst[v], P0, cidx)
            vals = tranche_values(ccash, v, cldf, P0)
            ent = {'rows': crow, 'cash': ccash, 'values': vals}
            if sh == -1:
                ent['values_spread'] = tranche_values(ccash, v, cldf, P0, P.BP)
            res['cond'][(v, sh)] = ent
    return res


def _coupon(T, c, mr, idx):
    if T['kind'] == 1:
        return min(T['cap'], max(T['floor'], idx[c] + T['margin']))
    return mr[c] + T['cpn0']


def _new_loan(T, c, cpn):
    L = dict(T)
    L['age0'] = -c
    L['cpn0'] = cpn
    return L


def _revolving_rows(loans, tpl, revolve, v0, orig_states, unit_states, A_path, mr, idx):
    """Pool rows of a revolving pool in one view; also the loans' states (orig, unit by month)."""
    orows, ost = pool_rows(loans, v0, orig_states, mr, idx)
    unit, ust = {}, {}
    for c in range(1, revolve + 1):
        tot = {k: [0.0] * P.NW for k in ROWS}
        ust[c] = []
        for kk, T in enumerate(tpl):
            if c > v0:
                cpn = _coupon(T, c, mr, idx)
                L = _new_loan(T, c, cpn)
                r, s = loan_rows(L, c, (T['bal0'], cpn, 0.0, [0.0] * P.LAG), mr, idx)
            else:
                st = unit_states[c][kk][v0]
                L = _new_loan(T, c, st[1])
                r, s = loan_rows(L, v0, st, mr, idx)
            ust[c].append(s)
            for k in ROWS:
                for w in range(P.NW):
                    tot[k][w] += r[k][w]
        unit[c] = tot
    A = {}
    for c in range(1, revolve + 1):
        if c <= v0:
            A[c] = A_path[c]
        else:
            x = orows['pr'][c] + orows['rc'][c]
            for k in range(1, c):
                x += A[k] * (unit[k]['pr'][c] + unit[k]['rc'][c])
            A[c] = x
    rows = {k: list(orows[k]) for k in ROWS}
    for c in range(1, revolve + 1):
        for k in ROWS:
            for w in range(P.NW):
                rows[k][w] += A[c] * unit[c][k][w]
    return rows, ost, ust, A


def run_revolving(pool, template, lnp, revolve, dates=(0, 60), shocks=(-1, 0, 3)):
    """Like run(), for a pool that buys template loans with all principal collections in
    months 1..revolve (unit cohorts scaled by the amount bought)."""
    import market as M
    loans = loans_of(pool)
    tpl = loans_of(template)
    P0 = sum(L['bal0'] for L in loans)
    mr, idx, _ = (list(x) for x in M.view(lnp, -1))
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * P.LAG) for L in loans]
    rows, ost, ust, A = _revolving_rows(loans, tpl, revolve, 0, st0, None, None, mr, idx)
    cash, resid, wst = waterfall(rows, 0, closing_state(P0), P0, idx, revolve)
    res = {'P0': P0, 'rows': rows, 'cash': cash, 'resid': resid, 'A': A, 'cond': {}}
    for v in dates:
        for sh in shocks:
            cmr, cidx, cldf = (list(x) for x in M.view(lnp, v, sh))
            crow, _, _, cA = _revolving_rows(loans, tpl, revolve, v, [s[v] for s in ost], ust, A,
                                             cmr, cidx)
            ccash, _, _ = waterfall(crow, v, wst[v], P0, cidx, revolve)
            ent = {'rows': crow, 'cash': ccash, 'values': tranche_values(ccash, v, cldf, P0), 'A': cA}
            if sh == -1:
                ent['values_spread'] = tranche_values(ccash, v, cldf, P0, P.BP)
            res['cond'][(v, sh)] = ent
    return res
