"""Schedule rewrites for single precision (applied to an in-memory copy of a schedule; the originals are not touched).

Each rewrite is a pattern a converter can recognise in the schedule (no model knowledge), except `stable_price`, which
is the hand-written stable form of DV01's shocked discount price. Every rewrite returns the number of sites changed
and records them in S["study_rewrites"] (original and new form, as text).

  stable_rates     (1 + x) ** c - 1      ->  expm1(c * log1p(x))           (a monthly rate from an annual one)
                   1 - (1 - q) ** c      ->  -expm1(c * log1p(-q))        (a monthly decrement from an annual one)
                   (1 + x) ** c - 1 with x a literal -> folded in float64 (a per-policy constant, nothing at run time)
  excess_growth    A * (1 + r)           ->  A + A * r                    (growth by a small rate: no 1 + r formed)
                   A * (1 - q)           ->  A - A * q                    (survival by a small decrement)
  compensate(cell) prev + x  in the cell's return  ->  add_comp(prev, x)   (Kahan, or Neumaier, accumulator)
  stable_price     (P ** (-12/n) + b) ** (-n/12)  ->  P * exp(-(n/12) * log1p(b * P ** (12/n)))   (DV01 mkt_price)
"""
import copy, json, math

F = "f64"


def C(v):
    return {"op": "const", "type": F, "value": v}


def is_const(n, v=None):
    return isinstance(n, dict) and n.get("op") == "const" and n["type"] == F and (v is None or n["value"] == v)


def is_one(n):
    return is_const(n, 1.0) or (isinstance(n, dict) and n.get("op") == "cast" and n["type"] == F
                                and n["x"].get("op") == "const" and n["x"]["value"] == 1)


def un(op, x): return {"op": op, "type": F, "x": x}
def bi(op, a, b): return {"op": op, "type": F, "a": a, "b": b}


def txt(n):
    if not isinstance(n, dict): return str(n)
    op = n["op"]
    if op == "const": return repr(n["value"])
    if op in ("local", "param", "data_scalar", "data_policy", "const_ref", "cur"): return n["name"]
    if op == "month": return "t"
    if op == "hist": return f"{n['name']}[{txt(n['t'])}]"
    if op in ("call_keyed", "call_pure"): return f"{n['name']}(..)"
    if op == "cast": return txt(n["x"])
    if op == "select": return f"({txt(n['a'])} if .. else {txt(n['b'])})"
    if op in ("expm1", "log1p", "exp", "log", "neg", "abs"): return f"{op}({txt(n['x'])})"
    sym = {"add": "+", "sub": "-", "mul": "*", "div": "/", "div_checked": "/", "pow": "**"}.get(op)
    if op == "add_comp": return f"add_comp({txt(n['a'])}, {txt(n['b'])})"
    if sym: return f"({txt(n['a'])} {sym} {txt(n['b'])})"
    return op


def bodies(S):
    for sec in ("constants", "pure_functions", "keyed_functions"):
        for b in S[sec]: yield b
    for b in S["month"]["cells"]: yield b
    for lv in S.get("levels", []):
        yield from bodies(lv["schedule"])


def rewrite_tree(S, fn, tag, only=None):
    """Apply fn(node) -> new node or None bottom-up to every expression of every body (or bodies in `only`)."""
    log = S.setdefault("study_rewrites", [])
    count = 0

    def walk(n, body):
        nonlocal count
        if not (isinstance(n, dict) and "op" in n): return n
        for k, v in list(n.items()):
            if isinstance(v, dict) and "op" in v: n[k] = walk(v, body)
            elif isinstance(v, list): n[k] = [walk(x, body) if isinstance(x, dict) else x for x in v]
        r = fn(n)
        if r is not None:
            count += 1
            log.append({"rewrite": tag, "body": body, "original": txt(n), "new": txt(r)})
            return r
        return n

    def stmts(L, body):
        for s in L:
            for k in ("x", "c"):
                if k in s: s[k] = walk(s[k], body)
            if s["s"] == "if": stmts(s["then"], body); stmts(s["else"], body)

    for b in bodies(S):
        if only is None or b["name"] in only: stmts(b["stmts"], b["name"])
    return count


def stable_rates(S, fold_literals=True, only=None):
    def fn(n):
        # (1 + x) ** c - 1
        if n["op"] == "sub" and is_one(n["b"]) and n["a"]["op"] == "pow" and is_const(n["a"]["b"]):
            base, c = n["a"]["a"], n["a"]["b"]
            if base["op"] == "add" and is_one(base["a"]):
                x = base["b"]
                if fold_literals and is_const(x):                      # a literal: fold in float64
                    return C(math.expm1(c["value"] * math.log1p(x["value"])))
                return un("expm1", bi("mul", un("log1p", x), C(c["value"])))
            if base["op"] == "const" and fold_literals:                # (literal) ** c - 1
                return C(math.expm1(c["value"] * math.log(base["value"])))
        # 1 - (1 - q) ** c
        if n["op"] == "sub" and is_one(n["a"]) and n["b"]["op"] == "pow" and is_const(n["b"]["b"]):
            base, c = n["b"]["a"], n["b"]["b"]
            if base["op"] == "sub" and is_one(base["a"]):
                q = base["b"]
                return un("neg", un("expm1", bi("mul", un("log1p", un("neg", q)), C(c["value"]))))
        return None
    return rewrite_tree(S, fn, "stable_rates", only)


def excess_growth(S, only=None):
    def small(r):
        return r.get("op") in ("cur", "hist", "const_ref", "call_pure", "local") or (r.get("op") == "cast")
    def fn(n):
        if n["op"] != "mul": return None
        for a, f in ((n["a"], n["b"]), (n["b"], n["a"])):
            if f["op"] == "add" and is_one(f["a"]) and small(f["b"]) and not is_const(f["b"]):
                return bi("add", a, bi("mul", copy.deepcopy(a), f["b"]))
            if f["op"] == "sub" and is_one(f["a"]) and small(f["b"]) and not is_const(f["b"]):
                return bi("sub", a, bi("mul", copy.deepcopy(a), f["b"]))
        return None
    return rewrite_tree(S, fn, "excess_growth", only)


def compensate(S, cells, kind="kahan"):
    """The cell's returned `prev + x` (prev a local or its own history) becomes a compensated add."""
    n = 0
    for b in bodies(S):
        if b["name"] not in cells: continue
        def fn(x, nm=b["name"]):
            if x["op"] == "add" and x["a"].get("op") in ("local", "hist", "select"):
                return {"op": "add_comp", "type": F, "a": x["a"], "b": x["b"], "acc": nm, "kind": kind}
            return None
        for s in b["stmts"]:
            pass
        # only the top expression of return statements
        def stm(L):
            nonlocal n
            for s in L:
                if s["s"] == "return":
                    r = fn(s["x"])
                    if r is not None:
                        S.setdefault("study_rewrites", []).append(
                            {"rewrite": "compensate_" + kind, "body": b["name"], "original": txt(s["x"]), "new": txt(r)})
                        s["x"] = r; n += 1
                if s["s"] == "if": stm(s["then"]); stm(s["else"])
        stm(b["stmts"])
    return n


def stable_price(S):
    """DV01 mkt_price: return (annual_factor + bump) ** (-tenor/12), annual_factor = base ** (-12/tenor)
    ->  base * exp(-(tenor/12) * log1p(bump * base ** (12/tenor)))   (same value in exact arithmetic)."""
    n = 0
    for SS in [S] + [lv["schedule"] for lv in S.get("levels", [])]:
        for f in SS["keyed_functions"]:
            if f["name"] != "mkt_price": continue
            def fix(L):
                nonlocal n
                for s in L:
                    if s["s"] == "if": fix(s["then"]); fix(s["else"])
                    if s["s"] == "let" and s["name"] == "annual_factor":
                        tenor = s["x"]["b"]["b"]                           # f64(local:tenor)
                        s["name"] = "annual_factor"                       # now: base ** (12 / tenor)
                        s["x"] = bi("pow", {"op": "local", "type": F, "name": "base"},
                                    bi("div_checked", C(12.0), copy.deepcopy(tenor)))
                        s["_tenor"] = tenor
                    if s["s"] == "return" and s["x"]["op"] == "pow" and s["x"]["a"]["op"] == "add":
                        tenor = {"op": "cast", "type": F, "x": {"op": "local", "type": "i64", "name": "tenor"}}
                        bump = s["x"]["a"]["b"]
                        g = bi("mul", bump, {"op": "local", "type": F, "name": "annual_factor"})
                        expo = bi("mul", un("neg", bi("div", tenor, C(12.0))), un("log1p", g))
                        s["x"] = bi("mul", {"op": "local", "type": F, "name": "base"}, un("exp", expo))
                        S.setdefault("study_rewrites", []).append(
                            {"rewrite": "stable_price", "body": "mkt_price",
                             "original": "(base ** (-12/tenor) + bump) ** (-tenor/12)",
                             "new": "base * exp(-(tenor/12) * log1p(bump * base ** (12/tenor)))"})
                        n += 1
                for s in L: s.pop("_tenor", None)
            fix(f["stmts"])
    return n


REGISTRY = {
    "stable_rates": lambda S: stable_rates(S),
    "excess_growth": lambda S: excess_growth(S),
    "stable_price": lambda S: stable_price(S),
    "kahan_pv": lambda S: compensate(S["levels"][0]["schedule"], {"pv_acc"}, "kahan"),
    "neumaier_pv": lambda S: compensate(S["levels"][0]["schedule"], {"pv_acc"}, "neumaier"),
    "kahan_ic": lambda S: compensate(S, {"interest_credited_pp"}, "kahan"),
}


def apply(S, names):
    """names: registry keys; "stable_rates@a,b" / "excess_growth@a,b" restrict a pattern rewrite to bodies a, b."""
    S = copy.deepcopy(S)
    counts = {}
    for nm in names:
        if "@" in nm:
            k, bl = nm.split("@"); only = set(bl.split(","))
            counts[nm] = {"stable_rates": lambda S: stable_rates(S, only=only),
                          "excess_growth": lambda S: excess_growth(S, only=only)}[k](S)
        else:
            counts[nm] = REGISTRY[nm](S)
    S.setdefault("study", {})["transforms"] = counts
    return S, counts
