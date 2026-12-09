"""Review experiment: the study's model layer (experiments/relproj/relproj.py, imported unchanged)
extended by what the first real formulas of VA_US_SEC need, and a slice of that model written on it.

Extensions (each is something relproj.py cannot express, see probes/probes.py):
  tnum(t)            the month as a number (duration = duration at the valuation date + t)
  ge, le, floordiv, power
  lookup(table, i, j)  a table read by per-policy indices, clamped to the table (rows that a scalar
                       model would never evaluate still index it in a vector model)
  an Expr evaluator over NumPy vectors: the engine's execution model (every variable, every
  month, all policies at once, order fixed when the model is traced), standing in for the Rust
  engine, which has none of these operations and takes no data from outside

The slice: the 13 formulas behind VA_US_SEC's monthly mortality rate (the policy clock, the
frame's two edges, attained age, the table lookup, the monthly conversion). Its values are
compared with the live modelx model's for every (policy, month) that model evaluated.
NOT ported: the other 181 exercised formulas, i.e. the 131-formula core (unit ledger, the four
charges, withdrawals, GWB/GAWA/roll-up bases, decrements), which is one strongly connected web.
Usage: python relproj_x.py DUMP_DIR
"""
import json, sys
import numpy as np

sys.path.insert(0, __file__.rsplit("/", 3)[0] + "/experiments/relproj")
import relproj
from relproj import Model, Expr, as_expr, where, minimum, Time


# ---------------------------------------------------------------- extensions
def _vec(*xs):
    return "vec" if any(getattr(x, "kind", None) == "vec" for x in xs) else "scalar"

def tnum(t):
    return Expr("tnum", (t.off,), "scalar") if isinstance(t, Time) else float(t)

def _op(name, f):
    def g(a, b):
        if relproj._sym(a, b):
            a, b = as_expr(a), as_expr(b)
            return Expr(name, (a, b), _vec(a, b))
        return f(a, b)
    return g

ge = _op("ge", lambda a, b: np.asarray(a) >= b)
le = _op("le", lambda a, b: np.asarray(a) <= b)
lt = _op("lt", lambda a, b: np.asarray(a) < b)
floordiv = _op("floordiv", lambda a, b: np.floor_divide(a, b))
power = _op("pow", lambda a, b: np.power(a, b))
both = _op("and", lambda a, b: np.logical_and(a, b))

def lookup(table, i, j):
    if relproj._sym(i, j):
        return Expr("lookup", (table, as_expr(i), as_expr(j)), "vec")
    i = np.clip(np.asarray(i, dtype=np.int64), 0, table.shape[0] - 1)
    j = np.clip(np.asarray(j, dtype=np.int64), 0, table.shape[1] - 1)
    return table[i, j]

BIN = {"add": np.add, "sub": np.subtract, "mul": np.multiply, "div": np.divide, "min": np.minimum, "max": np.maximum,
       "lt": np.less, "gt": np.greater, "ge": np.greater_equal, "le": np.less_equal, "eq": np.equal,
       "and": np.logical_and, "floordiv": np.floor_divide, "pow": np.power}

def evaluate(e, cur, prev, inputs, t):
    """One expression over whole vectors (the engine's execution model)."""
    op, a = e.op, e.args
    if op == "const": return a[0]
    if op == "tnum": return float(t + a[0])
    if op == "in": return inputs[a[0]]
    if op == "ref": return (prev if a[1] == -1 else cur)[a[0]]
    if op == "lookup":
        i = evaluate(a[1], cur, prev, inputs, t); j = evaluate(a[2], cur, prev, inputs, t)
        return lookup(a[0], i, j)
    if op == "where":
        c, x, y = (evaluate(v, cur, prev, inputs, t) for v in a)
        return np.where(c, x, y)
    x, y = (evaluate(v, cur, prev, inputs, t) for v in a)
    return BIN[op](x, y)

def run_traced(M, inputs, T, outputs):
    """Trace once, then run month by month over all policies. Returns {name: array (T, N)}."""
    M.compile(outputs=outputs)
    n = len(next(iter(inputs.values())))
    out = {o: np.zeros((T, n)) for o in outputs}
    prev = {}
    for t in range(T):
        cur = {}
        for name in M._order:                       # the order was fixed by the trace
            cur[name] = evaluate(M._step[name], cur, prev, inputs, t)
        for o in outputs:
            out[o][t] = cur[o]
        prev = cur
    return out


# ---------------------------------------------------------------- the slice of VA_US_SEC
def build(D, omega_age):
    M = Model("va_mortality_slice")
    age_at_entry, duration_mth_init, mort_schedule = M.input("age_at_entry"), M.input("duration_mth_init"), M.input("mort_schedule")
    table = D["mort_table_array"]; top = D["mort_last_age"]; base = D["mort_age_base"]

    @M.per_instrument
    def duration_mth(t):                 # VA: duration_mth_init() + t
        return duration_mth_init() + tnum(t)

    @M.per_instrument
    def duration(t):                     # VA: duration_mth(t) // 12
        return floordiv(duration_mth(t), 12.0)

    @M.per_instrument
    def age(t):                          # VA: age_at_entry() + duration(t)
        return age_at_entry() + duration(t)

    @M.per_instrument
    def maturity_mth(t):                 # VA: maturity_mth() = 12 * policy_term(), no time argument:
        return 12.0 * (omega_age - age_at_entry())   # here it must be given one, or be made an input

    @M.per_instrument
    def is_active(t):                    # VA: 0 <= duration_mth(t) < maturity_mth()  (a chained comparison)
        return both(ge(duration_mth(t), 0.0), lt(duration_mth(t), maturity_mth(t)))

    @M.per_instrument
    def mort_rate(t):                    # VA: if not is_active(t): return 0.0; return mort_rate_base_at(age(t))
        # mort_rate_base_at(x) is a formula of the age, not of t; its two range checks raise.
        # In vector form it is inlined, the checks are dropped, and the lookup is clamped,
        # because rows outside their cover still index the table.
        return where(is_active(t), lookup(table, mort_schedule(), minimum(age(t), float(top)) - base), 0.0)

    @M.per_instrument
    def mort_rate_mth(t):                # VA: 1.0 - (1.0 - mort_rate(t)) ** (1.0 / 12.0)
        return 1.0 - power(1.0 - mort_rate(t), 1.0 / 12.0)
    return M


def main():
    dump = sys.argv[1]
    meta = json.load(open(dump + "/data.json")); refs = json.load(open(dump + "/refs.json"))["refs"]
    D = {}
    for k, v in meta.items():
        if v["kind"] == "scalar": D[k] = v["value"]
        elif v["kind"] == "array":
            D[k] = np.fromfile(f"{dump}/data/{k}.bin", dtype=v["dtype"]).reshape(v["shape"], order="F")
    inputs = {"age_at_entry": D["age_at_entry"].astype(float), "duration_mth_init": D["duration_mth"].astype(float),
              "mort_schedule": D["mort_schedule"].astype(float)}
    M = build(D, refs["omega_age"]["value"])
    cells = ["duration_mth", "duration", "age", "is_active", "mort_rate", "mort_rate_mth"]
    T = 740
    out = run_traced(M, inputs, T, cells)
    total = same = 0; worst = 0.0
    for c in cells:
        r = np.fromfile(f"{dump}/ref/{c}.bin").reshape(-1, 5)
        r = r[r[:, 1] < T]
        mine = out[c][r[:, 1].astype(int), r[:, 0].astype(int)].astype(float)
        eq = mine == r[:, 4]
        total += len(r); same += int(eq.sum())
        if (~eq).any(): worst = max(worst, float(np.max(np.abs(mine[~eq] - r[~eq, 4]) / np.maximum(np.abs(r[~eq, 4]), 1e-300))))
        print(f"  {c:14} {len(r):6} reference values, {int(eq.sum()):6} bit-equal")
    n = len(inputs["age_at_entry"])
    print(f"slice of VA_US_SEC on the extended traced layer: {len(M.vars)} variables for 13 formulas of the model; {same} of {total} reference values bit-equal, "
          f"max relative difference {worst:.1e}")
    months = json.load(open(dump + "/types.json"))["months"]
    print(f"evaluated {n} policies x {T} months x {len(M.vars)} variables = {n * T * len(M.vars)} values; the scalar model asked for {total} of them "
          f"(policy-months inside the cover: {months} of {n * T})")


if __name__ == "__main__":
    main()
