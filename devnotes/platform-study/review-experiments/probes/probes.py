"""Review experiment: what the study's model layer (experiments/relproj/relproj.py, unchanged)
can and cannot express. Each probe is a construct that occurs in real projection models
(the lifelib libraries in this repository use all of them). A probe passes when the model
both traces and runs live. The text of each failure is printed.
Usage: python probes.py
"""
import sys
import traceback

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 3)[0] + "/experiments/relproj")
import relproj
from relproj import Model, where, maximum, sum_over

N = 4
INP = dict(a=np.array([1.0, 2.0, 3.0, 4.0]), term=np.array([2.0, 3.0, 5.0, 8.0]), r=[0.01 * k for k in range(40)])


def base():
    M = Model("probe")
    a, term = M.input("a"), M.input("term")
    r = M.time_series("r")
    return M, a, term, r


def probe(title, build, out):
    res = []
    for mode in ("trace", "live"):
        try:
            M = build()
            if mode == "trace":
                M.compile(outputs=[out])
            else:
                M.live(dict(INP))
                M.value(out, 6)
            res.append(f"{mode}: ok")
        except RecursionError:
            res.append(f"{mode}: FAILS (RecursionError: unbounded recursion)")
        except Exception as e:  # noqa: BLE001
            res.append(f"{mode}: FAILS ({type(e).__name__}: {str(e)[:110]})")
    print(f"{title}\n    " + "\n    ".join(res))


def p1():      # t used as a number: policy duration, calendar month, anniversary test
    M, a, term, r = base()
    @M.per_instrument
    def x(t):
        return a() * (1.0 + t / 12.0)
    return M


def p2():      # per-policy horizon: a benefit paid when t reaches the policy's term
    M, a, term, r = base()
    @M.per_instrument
    def x(t):
        return where(t == term(), a(), 0.0)
    return M


def p3():      # an event at a fixed month (a management action date)
    M, a, term, r = base()
    @M.total
    def x(t):
        if t == 12:
            return 1.0
        return 0.0
    return M


def p4():      # backward recursion: present value from the next month's value
    M, a, term, r = base()
    @M.total
    def pv(t):
        if t == 30:
            return 0.0
        return (pv(t + 1) + 1.0) / (1.0 + r(t))
    return M


def p5():      # a lag longer than one month (a 12-month moving average, a year-ago value)
    M, a, term, r = base()
    @M.total
    def y(t):
        if t == 0:
            return 1.0
        return y(t - 1) * 1.01
    @M.total
    def x(t):
        return y(t) - y(t - 2)
    return M


def p6():      # a second argument besides t (benefit type, risk driver, fund, stress id)
    M, a, term, r = base()
    @M.per_instrument
    def claims(t, kind):
        return a() * (1.0 if kind == "death" else 0.5)
    @M.total
    def x(t):
        return sum_over(claims(t, "death") + claims(t, "lapse"))
    return M


def p7():      # a variable that is not a function of t at all (a constant per policy, a table)
    M, a, term, r = base()
    @M.per_instrument
    def loading():
        return a() * 0.1
    @M.per_instrument
    def x(t):
        return loading() * 2.0
    return M


def p8():      # a rate looked up by a state (mortality by attained age, lapse by duration)
    M, a, term, r = base()
    table = np.linspace(0.001, 0.05, 100)
    @M.per_instrument
    def age(t):
        if t == 0:
            return a() + 40.0
        return age(t - 1) + 1.0
    @M.per_instrument
    def q(t):
        return table[age(t).astype(int)]
    return M


def p9():      # a series read at t-1 (last month's rate) or at a shifted date
    M, a, term, r = base()
    @M.per_instrument
    def x(t):
        if t == 0:
            return a()
        return a() * r(t - 1)
    return M


def p10():     # a Python branch on a model value (the study's planted mistake no. 2; modelx allows it)
    M, a, term, r = base()
    @M.total
    def s(t):
        return sum_over(a()) - 3.0 * t if False else sum_over(a())
    @M.total
    def x(t):
        if s(t) > 5.0:
            return 1.0
        return 0.0
    return M


def p11():     # functions from numpy / math inside a formula (exp, log, power)
    M, a, term, r = base()
    @M.per_instrument
    def x(t):
        return np.exp(-r(t)) * a() ** 0.5
    return M


def p12():     # a solve inside a month: iterate until a total reaches a target
    M, a, term, r = base()
    @M.total
    def x(t):
        lo, hi = 0.0, 1.0
        for _ in range(30):
            mid = 0.5 * (lo + hi)
            if sum_over(a() * mid) > 5.0:
                hi = mid
            else:
                lo = mid
        return lo
    return M


def p13():     # sums by key (per fund, per asset class) and a second row set (assets and liabilities)
    M, a, term, r = base()
    fund = M.input("fund")
    @M.total
    def x(t):
        return sum_over(a(), by=fund())
    return M


def p14():     # the opening value of a variable taken from another variable at t = 0
    M, a, term, r = base()
    @M.per_instrument
    def y(t):
        return a() * 2.0
    @M.per_instrument
    def x(t):
        if t == 0:
            return y(t)
        return x(t - 1) + y(t)
    return M


for title, b, out in [
    ("1. t used as a number (duration, calendar month)", p1, "x"),
    ("2. per-policy horizon: where(t == term, ...)", p2, "x"),
    ("3. an event at a fixed month: if t == 12", p3, "x"),
    ("4. backward recursion: pv(t) from pv(t+1)", p4, "pv"),
    ("5. a lag of two months", p5, "x"),
    ("6. a second argument besides t", p6, "x"),
    ("7. a variable with no t (constant per policy)", p7, "x"),
    ("8. table lookup by a state variable (mortality by age)", p8, "q"),
    ("9. a series read at t-1", p9, "x"),
    ("10. a Python branch on a model value", p10, "x"),
    ("11. numpy/math functions in a formula (exp, power)", p11, "x"),
    ("12. a solve by bisection inside a month", p12, "x"),
    ("13. a sum by key", p13, "x"),
    ("14. opening value from another variable at t = 0", p14, "x"),
]:
    probe(title, b, out)
