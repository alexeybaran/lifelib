"""Independent plain-Python oracle for ABS-2 (lists, dicts and math only). It is the specification.

Extended from X-ABS's oracle: the behavioural model is a separate object (standard formulas
with coefficient dicts, or user rates: CPR/CDR by age, or tables by loan and month), the rows
split scheduled and unscheduled principal, the recovery lag is an input, and the burnout state
accrues while the loan is before maturity whatever its balance (so that every rate is
independent of the balance; X-ABS accrued it only while the balance was positive, which differs
only for loans already dead at a valuation date, whose flows are zero either way).

LOAN, month w = v0+1 .. last from the state at the close of v0 (balance, rate, cumulative
incentive, defaults of months v0-lag+1..v0); a_prev = age0 + w - 1, a = a_prev + 1:
  rate:   fixed -> cpn0; floating -> at a_prev % rfreq == 0 reset to clip(idx[w-1] + margin,
          floor, cap), else the previous month's rate
  alive:  balance > 0 and a_prev < term
  SMM, MDR from the behavioural model; frac = 0 while a <= io, 1 in the last payment, else
  r / ((1 + r)^n - 1), r = rate / 12, n = term - a_prev
  d = b MDR; sched = (b - d) frac; prepay = (b - d - sched) SMM; b' = b - d - sched - prepay
  net interest = (b - d) rate / 12 - (b - d) sfee / 12
  recovery(w) = d(w - lag) (1 - sev), loss(w) = d(w - lag) sev; nothing after month 360.
  last = min(360, max(v0, term - age0) + lag); states saved after last are zero; a loan dead at
  its start with no pending default is skipped when no state is wanted.
WATERFALL: ``waterfall`` (as X-ABS: senior fee; interest A1, A2, M, B with reserve draws and
unpaid interest carried; reserve replenished / released; principal distribution amount to an
OC target stepping down after month 36 unless a cumulative-loss or OC trigger has failed
(sticky); sequential or pro rata; write-downs B, M, A2, A1; clean-up call below 10%).
"""
import math

import params as P

ROWS = ('ni', 'sp', 'up', 'rc', 'bl', 'ls', 'df')


class Standard:
    """The standard model with coefficient dicts (params.PREPAY / DEFAULT / SEVERITY)."""

    def __init__(self, prepay=None, default=None, severity=None):
        self.p = dict(P.PREPAY, **(prepay or {}))
        self.d = dict(P.DEFAULT, **(default or {}))
        self.s = dict(P.SEVERITY, **(severity or {}))

    def smm(self, L, i, w, a, inc, cum, k):
        p = self.p
        turn = p['turnover'] * min(1.0, a / p['ramp'])
        refi = p['refi_max'] / (1.0 + math.exp(-(inc - p['refi_mid']) / p['refi_slope']))
        cpr = min(p['cpr_cap'], turn + refi * math.exp(-cum / p['burn']))
        return 1.0 - (1.0 - cpr) ** (1.0 / 12.0)

    def mdr(self, L, i, w, a, k):
        d = self.d
        if a < d['age_peak']:
            f = a / d['age_peak']
        else:
            f = max(d['age_floor'], 1.0 - d['age_decline'] * (a - d['age_peak']) / d['age_span'])
        if L['io'] > 0 and L['io'] < a <= L['io'] + d['io_shock_m']:
            f = f * d['io_shock']
        x = L['ltv'] / d['ltv_ref']
        cdr = min(d['cdr_cap'], d['cdr_base'] * math.exp(-(L['fico'] - d['fico_ref']) / d['fico_scale'])
                  * x * x * f)
        return 1.0 - (1.0 - cdr) ** (1.0 / 12.0)

    def sev(self, L, i):
        s = self.s
        return min(s['sev_max'], max(s['sev_min'], s['sev_a'] + s['sev_b'] * (L['ltv'] - s['sev_pivot'])))


class ByAge(Standard):
    """User model: CPR and/or CDR given as vectors by loan age (None keeps the standard one)."""

    def __init__(self, cpr=None, cdr=None, **kw):
        super().__init__(**kw)
        self.cpr, self.cdr = cpr, cdr

    def smm(self, L, i, w, a, inc, cum, k):
        if self.cpr is None:
            return super().smm(L, i, w, a, inc, cum, k)
        return 1.0 - (1.0 - self.cpr[a]) ** (1.0 / 12.0)

    def mdr(self, L, i, w, a, k):
        if self.cdr is None:
            return super().mdr(L, i, w, a, k)
        return 1.0 - (1.0 - self.cdr[a]) ** (1.0 / 12.0)


class Tables(Standard):
    """User model: SMM / MDR given per loan and month (smm[k][i][w] by view, mdr[i][w])."""

    def __init__(self, smm, mdr, **kw):
        super().__init__(**kw)
        self.t_smm, self.t_mdr = smm, mdr

    def smm(self, L, i, w, a, inc, cum, k):
        return self.t_smm[k][i][w]

    def mdr(self, L, i, w, a, k):
        return self.t_mdr[i][w]


def loan_rows(L, i, v0, state, mr, idx, beh, lag=P.LAG, k=0, want_states=True):
    """Rows {name: 361-list} of loan i from state (bal, rate, cum, pend[lag]) at v0; and its
    states {v: (bal, rate, cum, pend)} at every close v0..last (zero after)."""
    out = {r: [0.0] * P.NW for r in ROWS}
    bal, rate, cum, pend = state
    states = {}
    last = min(P.N_MONTHS, max(v0, L['term'] - L['age0']) + lag)
    if bal == 0.0 and not any(pend) and not want_states:
        return out, states
    hist = {v0 - lag + 1 + j: pend[j] for j in range(lag)}
    sev = beh.sev(L, i)
    out['bl'][v0] = bal
    states[v0] = (bal, rate, cum, list(pend))
    for w in range(v0 + 1, last + 1):
        a_prev = L['age0'] + w - 1
        a = a_prev + 1
        if L['kind'] == 1 and a_prev % L['rfreq'] == 0:
            rate = min(L['cap'], max(L['floor'], idx[w - 1] + L['margin']))
        elif L['kind'] == 0:
            rate = L['cpn0']
        d = 0.0
        if a_prev < L['term']:
            inc = rate - mr[w - 1]
            if bal > 0.0:
                smm = beh.smm(L, i, w, a, inc, cum, k)
                mdr = beh.mdr(L, i, w, a, k)
                n_rem = L['term'] - a_prev
                if a <= L['io']:
                    frac = 0.0
                elif n_rem == 1:
                    frac = 1.0
                else:
                    r = rate / 12.0
                    frac = 1.0 / n_rem if r == 0.0 else r / ((1.0 + r) ** n_rem - 1.0)
                d = bal * mdr
                perf = bal - d
                sched = perf * frac
                prep = (perf - sched) * smm
                bal = perf - sched - prep
                out['ni'][w] = perf * rate / 12.0 - perf * L['sfee'] / 12.0
                out['sp'][w] = sched
                out['up'][w] = prep
                out['df'][w] = d
            cum = cum + max(inc, 0.0) / 12.0
        else:
            bal = 0.0
        hist[w] = d
        dl = hist.get(w - lag, 0.0)
        out['rc'][w] = dl * (1.0 - sev)
        out['ls'][w] = dl * sev
        out['bl'][w] = bal
        states[w] = (bal, rate, cum, [hist.get(w - lag + 1 + j, 0.0) for j in range(lag)])
    return out, states


def pool_rows(loans, v0, states, mr, idx, beh, lag=P.LAG, k=0, want_states=True, ids=None):
    tot = {r: [0.0] * P.NW for r in ROWS}
    all_states = []
    for n, (L, st) in enumerate(zip(loans, states)):
        i = n if ids is None else ids[n]
        rr, s = loan_rows(L, i, v0, st, mr, idx, beh, lag, k, want_states)
        for r in ROWS:
            row, t = rr[r], tot[r]
            for w in range(P.NW):
                t[w] += row[w]
        all_states.append(s)
    return tot, all_states


def state_of(s, v, lag=P.LAG):
    """A loan's state at close v from its states dict (zero after its last month)."""
    return s.get(v, (0.0, 0.0, 0.0, [0.0] * lag))


def closing_state(P0):
    return {'bal': [P0 * s for s in P.TR_SHARE], 'unpaid': [0.0] * len(P.TR_SHARE),
            'res': P.RESERVE_PCT * P0, 'failed': False, 'called': False, 'cumloss': 0.0}


def waterfall(rows, v0, st, P0, idx, revolve=0, lag=P.LAG):
    """Tranche cash [j][w] and the deal state at every close >= v0 (rows: dict of 361-lists)."""
    ntr = len(P.TR_SHARE)
    bal = list(st['bal']); unpaid = list(st['unpaid']); res = st['res']
    failed, called, cumloss = st['failed'], st['called'], st['cumloss']
    cash = [[0.0] * P.NW for _ in range(ntr)]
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
        for j in range(ntr):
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
            res = target
        excess = avail
        pc = rows['sp'][w] + rows['up'][w] + rows['rc'][w]
        if w <= revolve:
            pc = 0.0
        if call:
            pc += rows['bl'][w] + sum(rows['rc'][w + 1:min(w + lag, P.N_MONTHS) + 1])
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
        prin = [0.0] * ntr
        if stepped and not call and notes_prev > 0.0:
            for g in sorted(set(P.TR_GROUP)):
                members = [j for j in range(ntr) if P.TR_GROUP[j] == g]
                left = dist * sum(bal[j] for j in members) / notes_prev
                for j in members:
                    prin[j] = min(bal[j], left)
                    left -= prin[j]
        else:
            left = dist
            for j in range(ntr):
                prin[j] = min(bal[j], left)
                left -= prin[j]
        after = [bal[j] - prin[j] for j in range(ntr)]
        coll = 0.0 if call else rows['bl'][w]
        defi = max(0.0, sum(after) - coll)
        for j in reversed(range(ntr)):
            wd = min(after[j], defi)
            defi -= wd
            after[j] -= wd
        for j in range(ntr):
            cash[j][w] += prin[j]
        bal = after
        if call or w == P.N_MONTHS:
            res = 0.0
        if call:
            called = True
        states[w] = {'bal': list(bal), 'unpaid': list(unpaid), 'res': res, 'failed': failed,
                     'called': called, 'cumloss': cumloss}
    return cash, states


def tranche_values(cash, v0, ldf, P0, bump=0.0):
    out = []
    for j in range(len(P.TR_SHARE)):
        s = P.TR_DSPREAD[j] + bump
        pv = 0.0
        for w in range(v0 + 1, P.NW):
            pv += cash[j][w] * math.exp(ldf[w] - s * (w - v0) / 12.0)
        out.append(pv / (P.TR_SHARE[j] * P0))
    return out


INTS = ('kind', 'rfreq', 'term', 'age0', 'io')


def loans_of(pool):
    n = len(pool['bal0'])
    return [{k: (int(pool[k][i]) if k in INTS else float(pool[k][i])) for k in pool}
            for i in range(n)]


def run(pool, lnp, beh=None, dates=(0, 60), shocks=range(-1, P.N_KR), lag=P.LAG):
    """What the parity tests compare: rows, loan states, tranche cash on the path; per (date,
    shock): pool rows from the live loans' states at the date, tranche values (and the spread
    bump with shock -1)."""
    import market as M
    beh = beh or Standard()
    loans = loans_of(pool)
    P0 = sum(L['bal0'] for L in loans)
    mr, idx, _ = (list(x) for x in M.view(lnp, -1))
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * lag) for L in loans]
    rows, lst = pool_rows(loans, 0, st0, mr, idx, beh, lag)
    cash, wst = waterfall(rows, 0, closing_state(P0), P0, idx, lag=lag)
    res = {'P0': P0, 'rows': rows, 'cash': cash, 'lstates': lst, 'wstates': wst, 'cond': {}}
    for v in dates:
        live = [i for i, s in enumerate(lst) if state_of(s, v, lag)[0] > 0.0 or any(state_of(s, v, lag)[3])]
        for sh in shocks:
            cmr, cidx, cldf = (list(x) for x in M.view(lnp, v, sh))
            crow, _ = pool_rows([loans[i] for i in live], v, [state_of(lst[i], v, lag) for i in live],
                                cmr, cidx, beh, lag, k=sh + 1, want_states=False, ids=live)
            ccash, _ = waterfall(crow, v, wst[v], P0, cidx, lag=lag)
            ent = {'rows': crow, 'cash': ccash, 'values': tranche_values(ccash, v, cldf, P0),
                   'live': live}
            if sh == -1:
                ent['values_spread'] = tranche_values(ccash, v, cldf, P0, P.BP)
            res['cond'][(v, sh)] = ent
    return res


# ---------------------------------------------------------------- revolving pool

def _coupon(T, c, mr, idx):
    if T['kind'] == 1:
        return min(T['cap'], max(T['floor'], idx[c] + T['margin']))
    return mr[c] + T['cpn0']


def _new_loan(T, c, cpn):
    L = dict(T)
    L['age0'] = -c
    L['cpn0'] = cpn
    return L


def _revolving_rows(loans, tpl, sched, v0, orig_states, unit_states, A_path, mr, idx, beh, lag, k):
    """Pool rows of a revolving pool in one view: the cut-off loans plus, for each purchase month
    c, the unit cohort of templates sched[c] scaled by the amount bought A[c]."""
    orows, ost = pool_rows(loans, v0, orig_states, mr, idx, beh, lag, k)
    unit, ust = {}, {}
    for c in sorted(sched):
        tot = {r: [0.0] * P.NW for r in ROWS}
        ust[c] = {}
        wsum = sum(tpl[t]['bal0'] for t in sched[c])
        for t in sched[c]:
            T = tpl[t]
            if c > v0:
                cpn = _coupon(T, c, mr, idx)
                L = _new_loan(T, c, cpn)
                rr, s = loan_rows(L, ('new', c, t), c, (T['bal0'] / wsum, cpn, 0.0, [0.0] * lag), mr,
                                  idx, beh, lag, k)
            else:
                st = state_of(unit_states[c][t], v0, lag)
                L = _new_loan(T, c, st[1])
                rr, s = loan_rows(L, ('new', c, t), v0, st, mr, idx, beh, lag, k)
            ust[c][t] = s
            for r in ROWS:
                for w in range(P.NW):
                    tot[r][w] += rr[r][w]
        unit[c] = tot
    A = {}
    for c in sorted(sched):
        if c <= v0:
            A[c] = A_path[c]
        else:
            x = orows['sp'][c] + orows['up'][c] + orows['rc'][c]
            for c2 in sorted(sched):
                if c2 < c:
                    x += A[c2] * (unit[c2]['sp'][c] + unit[c2]['up'][c] + unit[c2]['rc'][c])
            A[c] = x
    rows = {r: list(orows[r]) for r in ROWS}
    for c in sorted(sched):
        for r in ROWS:
            for w in range(P.NW):
                rows[r][w] += A[c] * unit[c][r][w]
    return rows, ost, ust, A


def run_revolving(pool, template, sched, lnp, beh=None, dates=(0, 12, 60), shocks=(-1, 0, 3),
                  lag=P.LAG):
    """A pool that buys, in each month c of sched (c -> template indices), loans of those
    templates with all principal collections of the month (a recursion over months): a unit
    cohort per month, the templates' balances normalised to 1 within the month, scaled by A[c]."""
    import market as M
    beh = beh or Standard()
    loans = loans_of(pool)
    tpl = loans_of(template)
    P0 = sum(L['bal0'] for L in loans)
    revolve = max(sched)
    mr, idx, _ = (list(x) for x in M.view(lnp, -1))
    st0 = [(L['bal0'], L['cpn0'], 0.0, [0.0] * lag) for L in loans]
    rows, ost, ust, A = _revolving_rows(loans, tpl, sched, 0, st0, None, None, mr, idx, beh, lag, 0)
    cash, wst = waterfall(rows, 0, closing_state(P0), P0, idx, revolve, lag)
    res = {'P0': P0, 'rows': rows, 'cash': cash, 'A': A, 'cond': {}}
    for v in dates:
        for sh in shocks:
            cmr, cidx, cldf = (list(x) for x in M.view(lnp, v, sh))
            crow, _, _, cA = _revolving_rows(loans, tpl, sched, v,
                                             [state_of(s, v, lag) for s in ost], ust, A,
                                             cmr, cidx, beh, lag, sh + 1)
            ccash, _ = waterfall(crow, v, wst[v], P0, cidx, revolve, lag)
            ent = {'rows': crow, 'cash': ccash, 'values': tranche_values(ccash, v, cldf, P0),
                   'A': cA}
            if sh == -1:
                ent['values_spread'] = tranche_values(ccash, v, cldf, P0, P.BP)
            res['cond'][(v, sh)] = ent
    return res
