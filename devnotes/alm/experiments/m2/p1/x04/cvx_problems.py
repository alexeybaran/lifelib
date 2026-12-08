"""The seven gap-test problems stated directly in CVXPY from the raw arrays of ``m2opt.data``
(PLAN §6 D: "stated in D1-extended and in CVXPY").  Independent of m2opt's layer and standard
form: no Table, no lpDot, no protocol.  Used in X4 as the independent formulation and for the
D2 line count and build time.  Tie-break terms of the PuLP statements are left out (their
effect on the objective is below 1e-11 relative).

Each function returns (problem, objective in the user's sense as a callable of the solution).
``# --- user code`` / ``# --- end`` delimit the counted lines, as in m2opt/problems.py.
"""
import numpy as np
import scipy.sparse as sp
import cvxpy as cp

from m2opt import data


def common(U):
    # --- user code: common
    h, c = U.held, U.cand
    nh, nc = len(h['q']), len(c['price'])
    FX = data.FX
    total = U.total + float(U.cash0 @ FX)

    def G(codes, n_groups):                       # group-indicator matrix
        return sp.csr_matrix((np.ones(len(codes)), (codes, np.arange(len(codes)))),
                             shape=(n_groups, len(codes)))
    # --- end
    return h, c, nh, nc, FX, total, G


def limits(U, h, c, sell, buy, total, G, issuer_cap=0.02, bbb=0.30, sub_ig=0.05):
    # --- user code: limits
    caps = dict(cls=np.array([1.0, 0.55, 0.25, 0.12]),
                rating=np.array([1, 1, 1, bbb, sub_ig, sub_ig / 2]),
                ccy=np.array([1.0, 0.40, 0.15]),
                issuer=np.where(np.arange(400) < 9, 0.30, issuer_cap),
                sector=np.r_[1.0, [0.25] * 7])
    vh, vc = h['price'] * h['fx'], c['price'] * c['fx']
    cons = []
    for attr, cap in caps.items():
        k = len(cap)
        post = G(h[attr], k) @ cp.multiply(vh, h['q'] - sell) + G(c[attr], k) @ cp.multiply(vc, buy)
        cons.append(post <= cap * total)
    # --- end
    return cons


def p1_cashflow(U):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p1
    buy, sell = cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True)
    cash0 = float(U.cash0 @ FX)
    ccf_h = np.cumsum(h['cf'], 1)[:, :20] * h['fx'][:, None]
    ccf_c = np.cumsum(c['cf'], 1)[:, :20] * c['fx'][:, None]
    net = ((c['price'] + c['cost']) * c['fx']) @ buy - ((h['price'] - h['cost']) * h['fx']) @ sell
    cons = [sell <= h['q'],
            ccf_h.T @ (h['q'] - sell) + ccf_c.T @ buy >= np.cumsum(U.lcf)[:20] - cash0,
            net <= cash0]
    prob = cp.Problem(cp.Minimize(net), cons)
    # --- end
    return prob, lambda: prob.value


def p2_keyrate(U, band=0.05, turnover=0.10):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p2
    buy, sell = cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True)
    cash = cp.Variable(3, nonneg=True)
    fx = cp.Variable((3, 3), nonneg=True)                # base amount converted row -> column
    under = cp.Variable(data.NK, nonneg=True)
    over = cp.Variable(data.NK, nonneg=True)
    cons = [sell <= h['q'], cp.diag(fx) == 0, under <= band * U.lkr, over <= band * U.lkr]
    for k in range(3):
        mc, mh = c['ccy'] == k, h['ccy'] == k
        cons.append(cash[k] == U.cash0[k] - (c['price'] + c['cost'])[mc] @ buy[mc]
                    + (h['price'] - h['cost'])[mh] @ sell[mh]
                    + cp.sum(fx[:, k]) / FX[k] - cp.sum(fx[k, :]) / FX[k])
    cons.append(FX @ cash >= 0.01 * total)
    krh, krc = h['kr'] * h['fx'][:, None], c['kr'] * c['fx'][:, None]
    cons.append(krh.T @ (h['q'] - sell) + krc.T @ buy + under - over == U.lkr)
    dv01 = (h['dv01'] * h['fx']) @ (h['q'] - sell) + (c['dv01'] * c['fx']) @ buy
    cons += [dv01 >= 0.98 * U.ldv01, dv01 <= 1.02 * U.ldv01]
    cons += limits(U, h, c, sell, buy, total, G)
    cons.append((c['price'] * c['fx']) @ buy + (h['price'] * h['fx']) @ sell <= turnover * total)
    obj = ((h['carry'] * h['fx']) @ (h['q'] - sell) + (c['carry'] * c['fx']) @ buy
           - (c['cost'] * c['fx']) @ buy - (h['cost'] * h['fx']) @ sell - 1e-4 * cp.sum(fx)
           - 1e3 * cp.sum(under + over))
    prob = cp.Problem(cp.Maximize(obj), cons)
    # --- end
    return prob, lambda: prob.value


def p3_max_yield(U, turnover=0.20):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p3
    buy, sell = cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True)
    vh, vc = h['price'] * h['fx'], c['price'] * c['fx']
    cons = [sell <= h['q'],
            ((c['price'] + c['cost']) * c['fx']) @ buy <= ((h['price'] - h['cost']) * h['fx']) @ sell]
    cons += limits(U, h, c, sell, buy, total, G)
    hg_h, hg_c = h['rating'] <= 1, c['rating'] <= 1
    cons.append(vh[hg_h] @ (h['q'][hg_h] - sell[hg_h]) + vc[hg_c] @ buy[hg_c] >= 0.25 * total)
    cons.append(vc @ buy + vh @ sell <= turnover * total)
    prob = cp.Problem(cp.Maximize((h['yld'] * vh) @ (h['q'] - sell) + (c['yld'] * vc) @ buy), cons)
    # --- end
    return prob, lambda: prob.value


def p4_min_turnover(U):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p4
    buy, sell = cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True)
    cons = [sell <= h['q'],
            ((c['price'] + c['cost']) * c['fx']) @ buy
            <= ((h['price'] - h['cost']) * h['fx']) @ sell + float(U.cash0 @ FX) - 0.01 * total]
    cons += limits(U, h, c, sell, buy, total, G, issuer_cap=0.012, bbb=0.22, sub_ig=0.03)
    prob = cp.Problem(cp.Minimize((c['price'] * c['fx']) @ buy + (h['price'] * h['fx']) @ sell),
                      cons)
    # --- end
    return prob, lambda: prob.value


def p5_tracking(U, lam=50.0, turnover=0.15):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p5
    buy, sell = cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True)
    vh, vc = h['price'] * h['fx'], c['price'] * c['fx']

    def weight(attr, k):
        return (G(h[attr], k) @ cp.multiply(vh, h['q'] - sell) + G(c[attr], k) @ cp.multiply(vc, buy)) / total

    iss_cap = np.where(np.arange(400) < 9, 0.30, 0.02) * total
    cons = [sell <= h['q'],
            ((c['price'] + c['cost']) * c['fx']) @ buy <= ((h['price'] - h['cost']) * h['fx']) @ sell,
            G(h['issuer'], 400) @ cp.multiply(vh, h['q'] - sell)
            + G(c['issuer'], 400) @ cp.multiply(vc, buy) <= iss_cap,
            vc @ buy + vh @ sell <= turnover * total]
    krh, krc = h['kr'] * h['fx'][:, None], c['kr'] * c['fx'][:, None]
    kr_rel = cp.multiply(krh.T @ (h['q'] - sell) + krc.T @ buy, 1 / U.lkr) - 1.0
    carry = ((h['carry'] * h['fx']) @ (h['q'] - sell) + (c['carry'] * c['fx']) @ buy) / total
    obj = (carry - lam * cp.sum_squares(weight('cls', 4) - np.array([.40, .35, .15, .10]))
           - lam * cp.sum_squares(weight('ccy', 3) - np.array([.65, .27, .08]))
           - lam * 0.1 * cp.sum_squares(kr_rel))
    prob = cp.Problem(cp.Maximize(obj), cons)
    # --- end
    return prob, lambda: prob.value


def p6_lots(U, K=25, lot=1000.0, min_lots=1, max_lots=40):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p6
    lots = cp.Variable(nc, integer=True)
    pick = cp.Variable(nc, boolean=True)
    sell = cp.Variable(nh, nonneg=True)
    buy = lot * lots
    cons = [lots >= 0, lots <= max_lots, sell <= h['q'], lots <= max_lots * pick,
            lots >= min_lots * pick, cp.sum(pick) <= K,
            ((c['price'] + c['cost']) * c['fx']) @ buy
            <= ((h['price'] - h['cost']) * h['fx']) @ sell + float(U.cash0 @ FX) - 0.01 * total]
    dv01 = (h['dv01'] * h['fx']) @ (h['q'] - sell) + (c['dv01'] * c['fx']) @ buy
    cons += [dv01 >= 0.97 * U.ldv01, dv01 <= 1.03 * U.ldv01]
    cons += limits(U, h, c, sell, buy, total, G)
    prob = cp.Problem(cp.Maximize(((h['carry'] - h['cost']) * h['fx']) @ (h['q'] - sell)
                                  + ((c['carry'] - c['cost']) * c['fx']) @ buy), cons)
    # --- end
    return prob, lambda: prob.value


def p7_two_period(U, haircut=0.02, floor=0.01):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p7
    def roll(d):
        return d['price'] * (1 + d['yld']) * d['fx'] - d['cf'][:, 0] * d['fx']

    buy0, sell0 = cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True)
    buy1, sellh1, sellc1 = (cp.Variable(nc, nonneg=True), cp.Variable(nh, nonneg=True),
                            cp.Variable(nc, nonneg=True))
    cash0 = float(U.cash0 @ FX)
    spend0 = ((c['price'] + c['cost']) * c['fx']) @ buy0 - ((h['price'] - h['cost']) * h['fx']) @ sell0
    cons = [sell0 <= h['q'], spend0 <= cash0 - floor * total, sellh1 <= h['q'] - sell0,
            sellc1 <= buy0, buy1[c['tenor'] <= 1] == 0, sellh1[h['tenor'] <= 1] == 0,
            sellc1[c['tenor'] <= 1] == 0]
    receipts1 = (h['cf'][:, 0] * h['fx']) @ (h['q'] - sell0) + (c['cf'][:, 0] * c['fx']) @ buy0
    sales1 = (1 - haircut) * (roll(h) @ sellh1 + roll(c) @ sellc1)
    cash1 = cash0 - spend0 + receipts1 + sales1 - (roll(c) * 1.001) @ buy1
    cons.append(cash1 >= U.lcf[0] + floor * total)
    cons += limits(U, h, c, sell0, buy0, total, G)
    obj = ((h['carry'] * h['fx']) @ (2 * (h['q'] - sell0) - sellh1)
           + (c['carry'] * c['fx']) @ (2 * buy0 - sellc1 + buy1)
           + cash1 - (c['cost'] * c['fx']) @ buy0 - (h['cost'] * h['fx']) @ sell0)
    prob = cp.Problem(cp.Maximize(obj), cons)
    # --- end
    return prob, lambda: prob.value


def p5i_tracking_lots(U, K=25, lot=1000.0, max_lots=40, lam=50.0):
    h, c, nh, nc, FX, total, G = common(U)
    # --- user code: p5i
    lots = cp.Variable(nc, integer=True)
    pick = cp.Variable(nc, boolean=True)
    sell = cp.Variable(nh, nonneg=True)
    buy = lot * lots
    vh, vc = h['price'] * h['fx'], c['price'] * c['fx']
    cons = [lots >= 0, lots <= max_lots * pick, cp.sum(pick) <= K, sell <= h['q'],
            ((c['price'] + c['cost']) * c['fx']) @ buy <= ((h['price'] - h['cost']) * h['fx']) @ sell,
            vc @ buy + vh @ sell <= 0.15 * total]
    w = (G(h['cls'], 4) @ cp.multiply(vh, h['q'] - sell) + G(c['cls'], 4) @ cp.multiply(vc, buy)) / total
    carry = ((h['carry'] * h['fx']) @ (h['q'] - sell) + (c['carry'] * c['fx']) @ buy) / total
    prob = cp.Problem(cp.Maximize(carry - lam * cp.sum_squares(w - np.array([.40, .35, .15, .10]))),
                      cons)
    # --- end
    return prob, lambda: prob.value


PROBLEMS = dict(p1=p1_cashflow, p2=p2_keyrate, p3=p3_max_yield, p4=p4_min_turnover,
                p5=p5_tracking, p6=p6_lots, p7=p7_two_period, p5i=p5i_tracking_lots)
