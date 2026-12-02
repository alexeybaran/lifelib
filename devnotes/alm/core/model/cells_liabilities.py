"""Cells of ``Path[s].Liabilities``: the adapter over the lifelib product model (dv01_sec MYGA)
evaluated through collect (ARCHITECTURE 4.4), and of the static Space ``Compression``.

One-way coupled: the liabilities read ``Market`` (the same contexts the assets read), never the
portfolio.  Signs (2.1): payment > 0 is cash paid; value > 0 is an obligation; sensitivity =
value(shocked) - value(base).  ``c`` is a close (month c; node c + 1): the value is on the
path's Market[c + 1, j] (a node ``v`` is a market argument, a close ``c`` a liability one).  Shock
``j`` is an index of the market library's one shock list (``Scenarios.shock_list``), so the
liability key rates are the assets' (continuous, five tenors, per currency).

Model-point compression (owner's decision: embedded as an option, full precision by default):
``Compression.ratio`` > 1 replaces the policies by representatives chosen by k-means on each
policy's expected net cash flows from t0 (annual buckets) within strata (renewal
architecture x guarantee period x issued / not issued), the representative nearest each
centroid scaled by the cluster's size (premium x count) -- X-LIAB's method.  The error against
full precision is reported by ``Path[s].Liabilities.compression_error()``.
"""


# ---- Path[s].Liabilities -----------------------------------------------------------------------

def actual_sums():
    return Actual.collect().sum


def payment(t):
    """Net cash paid in month t (premiums received are negative payments)."""
    if 0 <= t < horizon:
        return -actual_sums().net_cf[t]
    return 0.0


def value(c, shock):
    if c not in closes:
        raise ValueError(f'liabilities are valued at the closes {closes} only (the opening '
                         f'states of the product model are kept there): add {c} to the '
                         'closes of the build')
    return Valuation.collect(c, shock).sum.pv


def sensitivity(c, j):
    return value(c, j) - value(c, -1)


def sensitivities(c):
    """Key-rate sensitivities at close c, as a vector over the reporting currency's keys."""
    out = np.zeros(len(kr_cols))
    for i, j in enumerate(kr_cols):
        out[i] = sensitivity(c, j)
    return out


def expected_flows(c):
    """Expected net payments after close c by month offset (base market at c)."""
    cf = Valuation.collect(c, -1).sum.cf
    out = np.zeros(len(cf))
    for k in cf:
        out[k] = -cf[k]
    return out


def compression_error():
    """Error of the compressed book against full precision at close -1 on this path: value
    (relative) and the five key-rate sensitivities (relative to the parallel sum), plus the
    representative count.  Full precision (no calibration pair is built): zeros."""
    if CalibValuation is None:
        n = len(Compression.full_indices())
        return {'points': n, 'policies': n, 'value_full': float(value(-1, -1)),
                'value': float(value(-1, -1)), 'value_rel_err': 0.0, 'kr_err_over_parallel': 0.0}
    full = [CalibValuation.collect(-1, s, j).sum.pv for j in (-1,) + tuple(kr_cols)]
    comp = [value(-1, j) for j in (-1,) + tuple(kr_cols)]
    fs = np.array(full[1:]) - full[0]
    cs = np.array(comp[1:]) - comp[0]
    par = abs(fs.sum())
    return {'points': len(Compression.points()), 'policies': len(Compression.full_indices()),
            'value_full': float(full[0]), 'value': float(comp[0]),
            'value_rel_err': float(abs(comp[0] - full[0]) / abs(full[0])),
            'kr_err_over_parallel': float(np.abs(cs - fs).max() / par) if par else 0.0}


# ---- Compression (static) ------------------------------------------------------------------

def full_indices():
    """The policies of the book (``sample_points``: a compilation trace's representative subset,
    () in every model run -- see ``model.compile``)."""
    if sample_points:
        return tuple(sample_points)
    return tuple(range(len(Data.point_id())))


def calib_flows():
    """Each policy's expected net cash flows from t0 on the deterministic path, monthly
    [policy, month] (one full-precision projection per policy)."""
    r = CalibValuation.collect(-1, 0, -1).individual
    ids = full_indices()
    n = max((len(r[i].cf) for i in ids), default=0)
    out = np.zeros((len(ids), n))
    for row, i in enumerate(ids):
        cf = r[i].cf
        for k in cf:
            out[row, k] = cf[k]
    return out


def selection():
    """(representative indices, weights) -- k-means within strata (X-LIAB ``select_reps``)."""
    ids = np.array(full_indices())
    n = len(ids)
    if ratio <= 1:
        return ids, np.ones(n)
    k = max(1, int(round(n / ratio)))
    cf0 = calib_flows()
    size = (np.asarray(Data.premium(), float) * np.asarray(Data.policy_count(), float))[ids]
    years = -(-cf0.shape[1] // 12)
    feats = np.zeros((n, years))
    for y in range(years):
        feats[:, y] = cf0[:, 12 * y:12 * y + 12].sum(1)
    if strata:
        arch = (np.asarray(Data.is_rollover()).astype(int) * 2
                + np.asarray(Data.is_annual_redeclare()).astype(int))[ids]
        key = np.array([f'{a}/{g}/{"future" if d < 0 else "inforce"}' for a, g, d in
                        zip(arch, np.asarray(Data.guar_period())[ids],
                            np.asarray(Data.duration_mth())[ids])])
    else:
        key = np.zeros(n, dtype=object)
    reps, w = [], []
    for g in [np.flatnonzero(key == u) for u in np.unique(key)]:
        kg = min(max(1, int(round(k * len(g) / n))), len(g))
        cent, lab = kmeans2(feats[g], kg, minit='++', seed=seed)
        for c in range(kg):
            mem = g[lab == c]
            if not len(mem):
                continue
            dd = ((feats[mem] - cent[c]) ** 2).sum(1)
            r = mem[dd.argmin()]
            reps.append(r)
            w.append(size[mem].sum() / size[r])
    o = np.argsort(reps)
    return ids[np.array(reps)[o]], np.array(w)[o]


def points():
    return tuple(int(i) for i in selection()[0])


def weights():
    sel, w = selection()
    return {int(i): float(x) for i, x in zip(sel, w)}


def weight(idx):
    return weights()[idx] if ratio > 1 else 1.0


# ---- Liabilities[s], annuity option ---------------------------------------------------------
# A level annuity in run-off, valued on the same market contexts (``liabilities='annuity'`` in
# build_model): the core's interface without the product model, for measurements that isolate
# the asset / portfolio core and for tests.  Same signs and Cells as the adapter above.

def ann_payment(t):
    if 0 <= t < annuity['term']:
        return annuity['amount'] * (1.0 - annuity['decay']) ** t
    return 0.0


def ann_value(c, shock):
    mk = Market[c + 1, shock].context()
    k = Scenarios.liab_curve()
    return float(sum(ann_payment(t) * mk.df_month(k, t - c) for t in range(c + 1, annuity['term'])))


def ann_expected_flows(c):
    return np.array([ann_payment(t) for t in range(c + 1, annuity['term'])])
