"""W6: the plain reference of numerical contract (b) for the simple policy (fixed proportions at
decisions, pro-rata funding; W1 run 0's settings), written as plain Python loops.

Contract (b), the library-defined order of arithmetic:

1. **Instrument index.**  i < nopen: the opening book's rows, in row order.  i = nopen + q: the
   q-th new issue bought in the run, in purchase order: decision month ascending, rating class
   ascending within a decision (one new issue per class bought).
2. **Sums over instruments** are one accumulator, starting at 0.0, adding one term per instrument
   held (units != 0) in index order; an instrument's legs in package-entry order.  Sums over
   classes, currencies and netting sets are sequential from 0.0 in index order.  No BLAS, no
   pairwise sums, no hash- or set-order.
3. **Per-element arithmetic** is Milestone I's (the expressions of ``m2/step.py`` with
   ``fixedprop2`` as ``kbook.pyx`` reproduces them; written out below), so contract (b) differs
   from Milestone I's (contract (a)) only in the order of summation.
4. Per-unit values (pv, pvc, pvd, leg values) and receipts per unit are the path's table
   (``nkern.kbook.PathTab``, N2), common to every form.  ``|x|`` is ``x if x >= 0 else -x``.

``run(refs, tb, b)`` returns the run month by month (``w6alm.path_arrays`` gives refs, tb).
Forms K (``nform_kb`` + ``kbookb``), C (``nform_cb``) and K+ (``nform_kpb``) are bit-equal to it.
"""
import numpy as np


def _ab(x):
    return x if x >= 0.0 else -x


def run(refs, tb, b=0.0, T=600):
    from nkern import kbook as kb
    L = {k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in refs.items()}
    C, NS, REP, G, nopen = L['C'], L['NS'], L['REP'], L['G'], L['nopen']
    fxf, acc, pay, isdec, dec, date = L['fxf'], L['acc'], L['pay'], L['isdec'], L['dec'], L['date']
    csa_ccy, csa_rate = L['csa_ccy'], L['csa_rate']
    gcls, ghs, glp, gcash, gdc, gnet = L['gcls'], L['ghs'], L['glp'], L['gcash'], L['gdc'], L['gnet']
    gpk_lo, ge_ratio, ge_ccy, ge_der = L['gpk_lo'], L['ge_ratio'], L['ge_ccy'], L['ge_der']
    roff, cand, cand_lo, dmon, wopen = L['roff'], L['cand'], L['cand_lo'], L['dmon'], L['wopen']
    fxc, DPM, tol = L['fx_cost'], L['DPM'], L['tol']
    min_cash, opc, sweep_on = L['min_cash'], L['operating_cash'], L['sweep_on']
    t_pv, t_pvc, t_pvd, t_lv, t_R = kb.t_pv, kb.t_pvc, kb.t_pvd, kb.t_lv, kb.t_R

    def fx(t, k):
        return fxf[(t + 1) * C + k]

    target = b if b > 0 else L['ratio'] * L['liab0']
    ib = [0] * nopen                     # book of instrument i (0 opening, 1 + j decision j's pool)
    ip = list(range(nopen))              # row in its book
    ig = list(range(nopen))              # global row (roff[book] + row)
    # opening
    wpv = 0.0
    for i in range(nopen):
        wpv += wopen[i] * t_pv(tb, 0, i, -1)
    scale = (target - L['cash0']) / wpv
    u = [wopen[i] * scale for i in range(nopen)]
    mtm0 = [0.0] * NS
    for i in range(nopen):
        n = gnet[i]
        if n >= 0:
            mtm0[n] += u[i] * t_pvd(tb, 0, i, -1)
    coll = [mtm0[n] / fxf[csa_ccy[n]] for n in range(NS)]
    cash = []
    for k in range(C):
        s = 0.0
        for n in range(NS):
            if csa_ccy[n] == k:
                s = s + coll[n]
        cash.append((L['cash0'] if k == REP else 0.0) + s)
    out = dict(opening=dict(units=list(u), cash=list(cash), coll=list(coll), wpv=wpv,
                            scale=scale), months=[])
    w = tau = None
    for t in range(T):
        dt = date[t + 1]
        held = [i for i in range(len(u)) if u[i] != 0.0]
        # month t before trades, on the units after t - 1
        rec = [0.0] * C
        mtm = [0.0] * NS
        V = 0.0
        for i in held:
            x = u[i]
            g = ig[i]
            V += x * t_pv(tb, ib[i], ip[i], t)
            for e in range(gpk_lo[g], gpk_lo[g + 1]):
                rec[ge_ccy[e]] += (ge_ratio[e] * x) * t_R(tb, ib[i], ip[i], e - gpk_lo[g], t)
            if gnet[g] >= 0:
                mtm[gnet[g]] += x * t_pvd(tb, ib[i], ip[i], t)
        cash_pre = [cash[k] * acc[t * C + k] + rec[k] - pay[t * C + k] for k in range(C)]
        coll_pre = [coll[n] * acc[t * C + csa_rate[n]] for n in range(NS)]
        vm_pre = [mtm[n] / fx(t, csa_ccy[n]) - coll_pre[n] for n in range(NS)]
        cash_call = []
        for k in range(C):
            s = 0.0
            for n in range(NS):
                if csa_ccy[n] == k:
                    s = s + vm_pre[n]
            cash_call.append(cash_pre[k] + s)
        liq = cash_call[REP]
        for k in range(C):
            if k != REP:
                x = cash_call[k] * fx(t, k)
                if x > 0:
                    liq += x * (1.0 - fxc)
                else:
                    liq += x * (1.0 + fxc)
        crp = 0.0
        for k in range(C):
            crp += cash_pre[k] * fx(t, k)
        cfp = 0.0
        for n in range(NS):
            cfp += coll_pre[n] * fx(t, csa_ccy[n])
        value_pre = (crp - cfp) + V
        x = opc * value_pre
        floor = x if x > min_cash else min_cash
        need = floor - liq
        # trades
        dq = {}
        cost = 0.0
        kind = 0
        fs = 0.0
        xg = None
        if isdec[t]:
            kind = 1
            j = dec[t]
            trd = [i for i in held if u[i] > 0 and gcash[ig[i]] and glp[ig[i]] > dt]
            vv = {i: u[i] * t_pvc(tb, ib[i], ip[i], t) for i in trd}
            if w is None:                       # the run's first decision: weights, tenors
                H0 = [0.0] * G
                L0 = [0.0] * G
                for i in trd:
                    g = gcls[ig[i]]
                    H0[g] += vv[i]
                    L0[g] += vv[i] * ((glp[ig[i]] - dt) / DPM)
                S0 = 0.0
                for g in range(G):
                    S0 += H0[g]
                w = [H0[g] / S0 for g in range(G)]
                tau = [L0[g] / H0[g] if H0[g] > 0 else 0.0 for g in range(G)]
            H = [0.0] * G
            hsv = [0.0] * G
            at = [0] * G
            for i in trd:
                r = ig[i]
                g = gcls[r]
                v = vv[i]
                H[g] += v
                hsv[g] += v * ghs[r]
                if _ab((glp[r] - dt) / DPM - tau[g]) <= tol and v > 0:
                    at[g] = 1
            hsbar = [hsv[g] / H[g] if H[g] > 0 else 0.0 for g in range(G)]
            newc = [-1] * G
            dmin = [0.0] * G
            for kk in range(cand_lo[j + 1] - cand_lo[j]):
                r = roff[1 + j] + cand[cand_lo[j] + kk]
                g = gcls[r]
                d = _ab((glp[r] - dt) / DPM - tau[g])
                if newc[g] < 0 or d < dmin[g]:
                    newc[g] = kk
                    dmin[g] = d
            S = 0.0
            for g in range(G):
                S += H[g]
            X = liq - floor
            for it in range(4):
                y = 0.0
                for g in range(G):
                    xi = w[g] * (S + X) - H[g]
                    bi = xi > 0 and not at[g] and newc[g] >= 0
                    hk = ghs[roff[1 + j] + cand[cand_lo[j] + newc[g]]] if bi else hsbar[g]
                    y += hk * _ab(xi)
                X = liq - floor - y - fxc * _ab(X)
            xg = [0.0] * G
            buy = [False] * G
            f = [1.0] * G
            for g in range(G):
                xi = w[g] * (S + X) - H[g]
                if xi < -H[g]:
                    xi = -H[g]
                xg[g] = xi
                buy[g] = xi > 0 and not at[g] and newc[g] >= 0
                f[g] = 1.0 + xi / H[g] if (H[g] > 0 and not buy[g]) else 1.0
            for i in trd:
                g = gcls[ig[i]]
                dq[i] = u[i] * (f[g] - 1.0)
                cost += _ab(vv[i] * (f[g] - 1.0)) * ghs[ig[i]]
            for g in range(G):
                if buy[g]:
                    row = cand[cand_lo[j] + newc[g]]
                    ib.append(1 + j)
                    ip.append(row)
                    ig.append(roff[1 + j] + row)
                    u.append(0.0)
                    dq[len(u) - 1] = xg[g] / t_pvc(tb, 1 + j, row, t)
                    cost += _ab(xg[g]) * ghs[roff[1 + j] + row]
        elif need > 0:
            kind = 3
            net = 0.0
            E = []
            for i in held:
                if u[i] > 0 and glp[ig[i]] > dt:
                    pc = t_pvc(tb, ib[i], ip[i], t)
                    if pc > 0:
                        E.append((i, pc))
                        net += (u[i] * pc) * (1.0 - ghs[ig[i]])
            fs = need * (1.0 + fxc) / net if net > 0 else 0.0
            if fs > 0:
                kind = 2
                ks = fs if fs <= 1.0 else 1.0
                for i, pc in E:
                    dq[i] = -ks * u[i]
                    cost += (ks * (u[i] * pc)) * ghs[ig[i]]
        tc = [0.0] * C
        if kind in (1, 2):
            for i in sorted(dq):
                x = dq[i]
                if x == 0.0:
                    continue
                r = ig[i]
                for e in range(gpk_lo[r], gpk_lo[r + 1]):
                    lv = t_lv(tb, ib[i], ip[i], e - gpk_lo[r], t)
                    if ge_der[e]:
                        lc = ge_ccy[e]
                        d = gdc[r] if gdc[r] >= 0 else lc
                        tc[d] -= x * ge_ratio[e] * lv * fx(t, lc) / fx(t, d)
                    else:
                        tc[ge_ccy[e]] -= (ge_ratio[e] * x) * lv
            tc[REP] -= cost
        # units after month t
        for i in range(len(u)):
            p0 = u[i]
            if i in dq:
                x = dq[i]
                v = p0 + x
                if p0 != 0.0 and ((x < 0 and p0 > 0) or (x > 0 and p0 < 0)) \
                        and _ab(v) <= 1e-9 * (_ab(p0) if _ab(p0) > 1.0 else 1.0):
                    v = 0.0
            else:
                v = p0
            if v != 0.0 and glp[ig[i]] <= dt:
                v = 0.0
            u[i] = v
        mtm_post = [0.0] * NS
        mv = 0.0
        for i in range(len(u)):
            if u[i] != 0.0:
                mv += u[i] * t_pv(tb, ib[i], ip[i], t)
                if gnet[ig[i]] >= 0:
                    mtm_post[gnet[ig[i]]] += u[i] * t_pvd(tb, ib[i], ip[i], t)
        coll = [mtm_post[n] / fx(t, csa_ccy[n]) for n in range(NS)]
        vm = [coll[n] - coll_pre[n] for n in range(NS)]
        ps = []
        for k in range(C):
            s = 0.0
            for n in range(NS):
                if csa_ccy[n] == k:
                    s = s + vm[n]
            ps.append(cash_pre[k] + tc[k] + s)
        sw = [0.0] * C
        if sweep_on:
            for k in range(C):
                if k == REP:
                    s = 0.0
                    for jj in range(C):
                        if jj != REP and ps[jj] != 0.0:
                            usd = ps[jj] * fx(t, jj)
                            s = s + (usd - _ab(usd) * fxc)
                    sw[k] = s
                elif ps[k] != 0.0:
                    sw[k] = -ps[k]
        cash = [ps[k] + sw[k] for k in range(C)]
        cash_rep = 0.0
        for k in range(C):
            cash_rep += cash[k] * fx(t, k)
        collf = 0.0
        for n in range(NS):
            collf += coll[n] * fx(t, csa_ccy[n])
        value = cash_rep + mv - collf
        out['months'].append(dict(
            t=t, kind=kind, receipts=rec, mtm_pre=mtm, vsum_pre=V, cash_pre=cash_pre,
            coll_pre=coll_pre, liq=liq, value_pre=value_pre, floor=floor, need=need, fs=fs,
            xg=xg, cost=cost, tc=tc, mtm_post=mtm_post, mv=mv, coll=coll, cash=cash,
            sweep=sw, cash_rep=cash_rep, value=value,
            held=[i for i in range(len(u)) if u[i] != 0.0],
            units=[u[i] for i in range(len(u)) if u[i] != 0.0],
            trades={i: dq[i] for i in sorted(dq) if dq[i] != 0.0}))
    out['inst'] = dict(book=ib, prow=ip, grow=ig)
    return out
