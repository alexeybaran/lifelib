"""Review experiment: does the study's engine keep its 1.3x when the model has hundreds of
variables? The liability toy (19 variables) is declared K times in one Model, with distinct
names, either copy after copy ("blocked": each copy's variables are adjacent in the plan) or
interleaved (all copies of variable 1, then all copies of variable 2, ...: dependencies are
spread across the plan, as in a real model where a variable is read far from where it is set).
The hand-written equivalent costs K times the single toy (per-policy state stays in registers).
Usage: python bigmodel.py K blocked|interleaved plan.txt
"""
import sys, time
sys.path.insert(0, __file__.rsplit("/", 3)[0] + "/experiments/relproj")
from relproj import Model, minimum, maximum, sum_over


def build(K, interleaved):
    M = Model("big")
    av0, guar, sc0, qx, lapse0 = (M.input(n) for n in ("av0", "guar", "sc0", "qx", "lapse0"))
    rate = M.time_series("rate")
    V = [dict() for _ in range(K)]

    def defs(v):
        d = {}
        d["mort_rate"] = ("vec", lambda t: qx() if t == 0 else v["mort_rate"](t - 1) * 1.001)
        d["sc_months"] = ("vec", lambda t: sc0() if t == 0 else maximum(v["sc_months"](t - 1) - 1.0, 0.0))
        d["sc_rate"] = ("vec", lambda t: 0.07 * v["sc_months"](t) / 84.0)
        d["cred_rate"] = ("vec", lambda t: maximum(guar(), rate(t) - 0.015))
        d["lapse_rate"] = ("vec", lambda t: minimum(lapse0() * (1.0 + 20.0 * maximum(rate(t) - v["cred_rate"](t) - v["sc_rate"](t), 0.0)), 1.0) / 12.0)
        d["deaths"] = ("vec", lambda t: v["pols_if"](t - 1) * v["mort_rate"](t))
        d["lapses"] = ("vec", lambda t: (v["pols_if"](t - 1) - v["deaths"](t)) * v["lapse_rate"](t))
        d["pols_if"] = ("vec", lambda t: 1.0 if t == 0 else v["pols_if"](t - 1) - v["deaths"](t) - v["lapses"](t))
        d["interest"] = ("vec", lambda t: v["av_pp"](t - 1) * v["cred_rate"](t) / 12.0)
        d["av_pp"] = ("vec", lambda t: av0() if t == 0 else v["av_pp"](t - 1) + v["interest"](t))
        d["death_benefit"] = ("vec", lambda t: v["deaths"](t) * v["av_pp"](t))
        d["surrender_benefit"] = ("vec", lambda t: v["lapses"](t) * v["av_pp"](t) * (1.0 - v["sc_rate"](t)))
        d["inflation"] = ("scalar", lambda t: 1.0 if t == 0 else v["inflation"](t - 1) * 1.0016515813019202)
        d["expense"] = ("vec", lambda t: v["pols_if"](t - 1) * 5.0 * v["inflation"](t))
        d["net_cf"] = ("vec", lambda t: v["death_benefit"](t) + v["surrender_benefit"](t) + v["expense"](t))
        d["total_cf"] = ("scalar", lambda t: sum_over(v["net_cf"](t)))
        d["account_value"] = ("scalar", lambda t: sum_over(v["pols_if"](t) * v["av_pp"](t)))
        d["discount"] = ("scalar", lambda t: 1.0 if t == 0 else v["discount"](t - 1) / (1.0 + rate(t) / 12.0))
        d["pv_cf"] = ("scalar", lambda t: 0.0 if t == 0 else v["pv_cf"](t - 1) + v["total_cf"](t) * v["discount"](t))
        return d

    D = [defs(V[k]) for k in range(K)]
    names = list(D[0])
    pairs = [(n, k) for n in names for k in range(K)] if interleaved else [(n, k) for k in range(K) for n in names]
    for n, k in pairs:
        kind, fn = D[k][n]
        fn.__name__ = f"{n}_{k}"
        V[k][n] = M._decl(kind)(fn)
    return M


if __name__ == "__main__":
    K, mode = int(sys.argv[1]), sys.argv[2]
    M = build(K, mode == "interleaved")
    t0 = time.perf_counter()
    plan = M.compile(outputs=["total_cf_0", "pv_cf_0"])
    print(f"traced {len(M.vars)} variables in {(time.perf_counter() - t0) * 1000:.1f} ms")
    open(sys.argv[3], "w").write(plan)
