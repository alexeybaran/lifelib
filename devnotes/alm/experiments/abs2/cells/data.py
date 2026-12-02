"""Data: the loan tape (t_*), the revolving pool's templates (u_*) and purchase schedule.

Inputs are References (numpy arrays): t_bal0 .. t_sfee for the cut-off pool, u_* for the
templates, sched_c / sched_t (purchase month and template of every purchase, in month order),
revolve (number of purchase months; 0: a static pool).
"""


def tape():
    """The cut-off pool as the library's tape (dict of arrays)."""
    return {'bal0': t_bal0, 'kind': t_kind, 'cpn0': t_cpn0, 'margin': t_margin,
            'rfreq': t_rfreq, 'floor': t_floor, 'cap': t_cap, 'term': t_term, 'age0': t_age0,
            'io': t_io, 'fico': t_fico, 'ltv': t_ltv, 'sfee': t_sfee}


def n():
    return len(t_bal0)


def ids():
    return tuple(range(len(t_bal0)))


def pool_bal0():
    return float(t_bal0.sum())


def groups():
    """Behavioural buckets of the tape: (rep_p, gp, rep_d, gd) (api.buckets)."""
    return api.buckets(tape())


# scalar attributes of loan i (read by the per-loan reference Cells)

def kind(i):
    return int(t_kind[i])


def cpn0(i):
    return float(t_cpn0[i])


def margin(i):
    return float(t_margin[i])


def rfreq(i):
    return int(t_rfreq[i])


def floor_(i):
    return float(t_floor[i])


def cap(i):
    return float(t_cap[i])


def term(i):
    return int(t_term[i])


def age0(i):
    return int(t_age0[i])


def io(i):
    return int(t_io[i])


def fico(i):
    return float(t_fico[i])


def ltv(i):
    return float(t_ltv[i])


def sfee(i):
    return float(t_sfee[i])


def bal0(i):
    return float(t_bal0[i])


# revolving pool: templates t, purchase months c

def nrev():
    """Number of purchase months (0: a static pool)."""
    return int(revolve)


def starts():
    """Purchase month of every purchase (the library's start months)."""
    return np.ascontiguousarray(sched_c, dtype=np.int64)


def flat(c, t):
    """Index of purchase (c, t) among all purchases."""
    return int(np.nonzero((sched_c == c) & (sched_t == t))[0][0])


def bought(c):
    """Templates bought in month c (their number varies by month)."""
    return tuple(int(t) for t in sched_t[sched_c == c])


def weight(c, t):
    """Unit balance of template t in month c's purchase (the month's balances sum to 1)."""
    tt = sched_t[sched_c == c]
    return float(u_bal0[t] / u_bal0[tt].sum())


def new_tape():
    """Every purchase as a loan of the library's tape: unit balances, age0 = -c, cpn0 = the
    template's add-on (Path.new_tape / Date.new_tape set the coupon from a view's market at c:
    fixed, mortgage rate + add-on; floating, clip(index + margin, floor, cap))."""
    tt = sched_t
    w = np.array([weight(int(c), int(t)) for c, t in zip(sched_c, sched_t)])
    out = {'bal0': w, 'kind': u_kind[tt], 'cpn0': u_cpn0[tt], 'margin': u_margin[tt],
           'rfreq': u_rfreq[tt], 'floor': u_floor[tt], 'cap': u_cap[tt], 'term': u_term[tt],
           'age0': -sched_c, 'io': u_io[tt], 'fico': u_fico[tt], 'ltv': u_ltv[tt],
           'sfee': u_sfee[tt]}
    return {k: np.ascontiguousarray(v) for k, v in out.items()}


def ukind(t):
    return int(u_kind[t])


def ucpn0(t):
    return float(u_cpn0[t])


def umargin(t):
    return float(u_margin[t])


def urfreq(t):
    return int(u_rfreq[t])


def ufloor(t):
    return float(u_floor[t])


def ucap(t):
    return float(u_cap[t])


def uterm(t):
    return int(u_term[t])


def uio(t):
    return int(u_io[t])


def ufico(t):
    return float(u_fico[t])


def ultv(t):
    return float(u_ltv[t])


def usfee(t):
    return float(u_sfee[t])
