"""Per-variable precision of a schedule: which floating values are double in the `mixed` build.

The schedule's `precision.double` names the variables declared double: constants, month cells, pure and keyed
functions (their results), and data fields. Everything else that is floating is `real` (float32 in the `f32` and
`mixed` builds). annotate() writes on every floating node its precision in the mixed build:
  "p": "d"  computed and stored in float64
  "p": "r"  computed and stored in the build's default float (float32 in f32/mixed, float64 in f64)
by these rules (BACKEND-SPEC section 2a):
  - a variable (constant, month cell and its ring, function result, data field) is d if declared, else r;
    a body's locals have their body's precision;
  - an operation is d if any floating operand is d, else r;
  - a literal, and an integer converted to floating, take the precision of the operation they feed (they are
    "flexible"); a flexible value with no floating context is r;
  - a comparison compares in the join of its operands;
  - an assignment (return, let) converts to the target's precision: a d value assigned to an r variable is rounded
    once, there.
In the f64 build every floating node is float64; in the f32 build every one is float32; `p` matters only in mixed.
"""

FLOAT = "f64"          # the schedule's floating type: the build's float (f64, f32, or per node in mixed)
ARITH = ("add", "sub", "mul", "div", "div_checked", "floordiv", "mod", "pow", "min", "max", "neg", "abs", "round_n",
         "expm1", "log1p")
CMP = ("eq", "ne", "lt", "le", "gt", "ge")


def join(a, b):
    order = {None: 0, "x": 1, "r": 2, "d": 3}
    return a if order[a] >= order[b] else b


def annotate(S, double=None, compute_only=(), ops_double=()):
    """Write "p" on every floating node of schedule S (in place) for the double set `double` (default: the
    schedule's precision.double). Returns the set used.
    Analysis only (never in a published schedule): every operation in the bodies named in `compute_only` or
    `ops_double` is evaluated in double from its (single or double) inputs; a `compute_only` body's result is then
    stored and read in single. This bounds what a numerically stable single-precision form of that formula can
    achieve (exact evaluation, one rounding), without writing the stable form."""
    dbl = set(S.get("precision", {}).get("double", []) if double is None else double)
    conly, opsd = set(compute_only), set(ops_double)          # analysis only (see above)
    var = {}

    def all_ops_double(x):
        if isinstance(x, list):
            for y in x: all_ops_double(y)
        elif isinstance(x, dict):
            if x.get("type") == FLOAT and x.get("op") in ARITH + ("const", "cast", "select", "local"):
                x["p"] = "d"
            for v in x.values():
                if isinstance(v, (dict, list)): all_ops_double(v)
    for sec in ("constants", "pure_functions", "keyed_functions"):
        for b in S[sec]:
            var[b["name"]] = "d" if b["name"] in dbl else "r"
    for b in S["month"]["cells"]:
        var[b["name"]] = "d" if b["name"] in dbl else "r"
    dvar = {f["name"]: ("d" if f["name"] in dbl else "r") for f in S["inputs"]["fields"]}

    def pr(n, bp):
        """Bottom-up precision of a floating node: d, r or x (flexible); None for i64/bool."""
        op = n["op"]
        if n["type"] != FLOAT:
            return None
        if op == "const": return "x"
        if op == "local": return bp
        if op == "cast": return "x"                           # from i64/bool: exact integer value
        if op in ("data_scalar", "data_policy", "data_table"):
            return dvar[n["name"]]
        if op in ("const_ref", "cur", "hist", "call_pure", "call_keyed"):
            return var[n["name"]]
        if op == "select":
            return join(pr(n["a"], bp), pr(n["b"], bp))
        if op in ARITH:
            p = None
            for k in ("a", "b", "x"):
                if k in n and n[k]["type"] == FLOAT:
                    p = join(p, pr(n[k], bp))
            return p or "x"
        raise ValueError(f"floating node {op}")

    def resolve(n, ctx, bp):
        """Top-down: set "p" on floating nodes; walk every child."""
        op = n["op"]
        if n["type"] == FLOAT:
            p = pr(n, bp)
            p = ctx if p == "x" else p
            n["p"] = p or "r"
            here = n["p"]
        else:
            here = None
        if op in CMP:                                         # compare in the join of the operands
            j = join(pr(n["a"], bp), pr(n["b"], bp))
            j = "r" if j in ("x", None) else j
            resolve(n["a"], j, bp); resolve(n["b"], j, bp)
            return
        if op == "cast" and n["type"] != FLOAT and n["x"]["type"] == FLOAT:
            resolve(n["x"], "r", bp)                          # f64 -> i64: the operand in its own precision
            return
        for k, v in n.items():
            if k in ("op", "type", "p", "name", "value", "per_policy", "shift", "cached"):
                continue
            if isinstance(v, dict) and "op" in v:
                resolve(v, here if (here and v["type"] == FLOAT) else "r", bp)
            elif isinstance(v, list):
                for x in v:
                    if isinstance(x, dict) and "op" in x:
                        resolve(x, here if (here and x["type"] == FLOAT) else "r", bp)

    def stmts(L, bp):
        for s in L:
            k = s["s"]
            if k in ("let", "return"):
                resolve(s["x"], bp, bp)
            elif k == "set_param":
                resolve(s["x"], "r", bp)
            elif k == "if":
                resolve(s["c"], "r", bp)
                stmts(s["then"], bp); stmts(s["else"], bp)

    for b in S["constants"] + S["pure_functions"] + S["keyed_functions"] + S["month"]["cells"]:
        bp = "d" if b["name"] in conly else var[b["name"]]
        b["p"] = bp
        b.pop("store", None)
        if b["name"] in conly:
            b["store"] = "r"
        stmts(b["stmts"], bp)
        if b["name"] in conly or b["name"] in opsd:
            all_ops_double(b["stmts"])
    S.setdefault("precision", {})["double"] = sorted(dbl)
    return dbl
