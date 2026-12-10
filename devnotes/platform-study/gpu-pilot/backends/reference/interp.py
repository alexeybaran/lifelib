"""Reference interpreter of a neutral schedule (backends/schedule/<model>.json), in plain Python.

It reads only the schedule file and the prepared inputs folder it names (data.json, data/NAME.bin, results.json),
and writes the same output files as every back end. It is the executable form of BACKEND-SPEC.md: where the spec
and a back end disagree, this file decides. It is meant to be read; it is fast enough for the shipped books (about 0.1 s per policy).

    python3 interp.py SCHEDULE.json --book shipped|timing|N [--out DIR] [--inputs DIR]

  shipped : OUT/<check.shipped_out>  float64 [points, quantities, T] row-major, zero for t >= the policy's horizon
  timing  : OUT/<check.timing_out>   float64 [quantities, T] row-major: the timing book's totals
  N       : OUT/totals_N.bin         float64 [quantities, T]: totals of a book of N policies

A book of N policies is policy n = shipped policy n mod P, n = 0..N-1. A policy's results depend only on its data
row (the schedule never reads the policy index as a value), so each shipped policy is evaluated once and the book's
totals are summed in policy index order, month by month: the same additions, in the same order, as evaluating
every policy of the book in turn.

Only the standard library and numpy (for reading and writing the binary files) are used.
"""
import argparse, json, math, os, sys, time

import numpy as np

ERR = {"INDEX": 1, "DIV0": 2, "POW": 4, "RAISE": 8, "HIST": 16, "HORIZON": 32, "ROUND": 64}
I64_MIN, I64_MAX, I64_MOD = -2 ** 63, 2 ** 63 - 1, 2 ** 64


def wrap(x):
    """64-bit two's complement wrap-around (C#'s unchecked long, Rust's wrapping_*, Julia's Int64)."""
    if I64_MIN <= x <= I64_MAX:
        return x
    return (x - I64_MIN) % I64_MOD + I64_MIN


def f2i(x):
    """float -> i64: truncation toward zero; NaN -> 0, out of range saturates (the .NET 9+ conversion)."""
    if x != x: return 0
    if x >= 9.223372036854775807e18: return I64_MAX
    if x <= -9.223372036854775808e18: return I64_MIN
    return int(x)


# ----------------------------------------------------------------------------- the built-in functions (Py.cs)
def py_pow(iv, iw, st, f32=False):
    """float ** float with CPython's float_pow special cases; the core is the C library's pow (math.pow), or in
    binary32 the C library's powf (NumPy's float32 power)."""
    if iw == 0.0: return 1.0
    if iv != iv: return iv
    if iw != iw: return 1.0 if iv == 1.0 else iw
    if iv == 0.0 and iw < 0.0:
        st.err |= ERR["POW"]; return 0.0
    neg = False
    if iv < 0.0:
        if iw != math.floor(iw):
            st.err |= ERR["POW"]; return 0.0
        iv = -iv
        neg = math.fmod(abs(iw), 2.0) == 1.0
    if iv == 1.0: return -1.0 if neg else 1.0
    if f32:
        r = np.power(np.float32(iv), np.float32(iw))
        return -r if neg else r
    try:
        r = math.pow(iv, iw)
    except OverflowError:
        r = math.inf
    return -r if neg else r


def ipow(a, b, st):
    if b < 0:
        st.err |= ERR["POW"]; return 0
    r = 1
    while b > 0:
        if b & 1: r = wrap(r * a)
        a = wrap(a * a); b >>= 1
    return r


def round_n(x, n, st):
    """Python's round(x, n): the exact binary value of x rounded to n decimals, ties to even."""
    if x != x or math.isinf(x) or n > 323: return x
    if n < 0:
        st.err |= ERR["ROUND"]; return x
    return round(x, n)


NATIVE = False      # --native-math: the platform-native functions a back end may use (BACKEND-SPEC section 6a)
ROUND64 = False     # --round-f64: round_n in binary64 also in the f32 build (the rule before BACKEND-SPEC 2a changed)
GPU_REDUCE = False  # --gpu-reduce: book totals as the f32 GPU kernel forms them (BACKEND-TASK section 3)


def block_sum32(V):
    """The f32 build's device reduction of V [N, ...] (float32 values, policy index order): blocks of 128 threads;
    in each block a shuffle tree per warp of 32 (offsets 16, 8, 4, 2, 1), then the 4 warp sums added in warp order,
    all in float32; each block's sum converted to float64 once; the block partials added in block order in float64."""
    N = V.shape[0]
    tot = np.zeros(V.shape[1:], dtype=np.float64)
    for b0 in range(0, N, 128):
        blk = np.zeros((128,) + V.shape[1:], dtype=np.float32)
        blk[:min(128, N - b0)] = V[b0:b0 + 128]
        w = blk.reshape((4, 32) + V.shape[1:])
        for off in (16, 8, 4, 2, 1):
            w = w[:, :off] + w[:, off:2 * off]                 # lane i += lane i + off (float32)
        ws = w[:, 0]
        acc = ws[0]
        for k in (1, 2, 3):
            acc = acc + ws[k]                                  # warp order, float32
        tot += acc.astype(np.float64)
    return tot


def round_n_native(x, n, st):
    """Native rounding of the scaled value: round-half-even of x * 10^n in binary64, divided back. No exact decimal
    emulation (the alternative BACKEND-SPEC section 6a allows)."""
    if x != x or math.isinf(x) or n > 323: return x
    if n < 0:
        st.err |= ERR["ROUND"]; return x
    p = 10.0 ** n
    return float(round(x * p)) / p        # Python's round of a float to an integer: half to even


def pow_native(iv, iw, st, f32=False):
    """The C library's pow (powf in binary32) without CPython's special cases."""
    if f32:
        return np.power(np.float32(iv), np.float32(iw))
    try:
        return math.pow(iv, iw)
    except (OverflowError, ValueError):
        st.err |= ERR["POW"]; return 0.0


def round_i(x, st):
    if x != x or math.isinf(x):
        st.err |= ERR["ROUND"]; return 0
    return f2i(float(round(x)))          # nearest integer, ties to even


def ix(i, n, st):
    """A table index with Python's negative-index rule, checked."""
    if i < 0: i += n
    if i < 0 or i >= n:
        st.err |= ERR["INDEX"]; return 0
    return i


class Raised(Exception):
    pass


# ----------------------------------------------------------------------------- the interpreter
class Policy:
    """The state of the policy being evaluated: its data row, constants, current-month values, rings, caches."""
    __slots__ = ("row", "k", "cur", "ring", "lz", "err", "err_cell", "L", "T0")


class Interp:
    def __init__(self, sched, input_dir, prec="f64", double=None, compute_only=(), ops_double=()):
        """prec: f64 (every float is binary64), f32 (every float is binary32) or mixed (binary32 except the
        schedule's precision.double, or `double` if given). BACKEND-SPEC section 2a."""
        from precision import annotate
        self.prec = prec
        if prec == "mixed" or double is not None or compute_only or ops_double:
            annotate(sched, double, compute_only, ops_double)
        self.S = sched
        self.dir = input_dir
        meta = json.load(open(os.path.join(input_dir, "data.json")))
        self.P, self.T = sched["inputs"]["points"], sched["inputs"]["T"]
        self.Q = [q["name"] for q in sched["quantities"]]
        self.fields = {f["name"]: f for f in sched["inputs"]["fields"]}
        self.data = {}
        for f in sched["inputs"]["fields"]:
            if f["role"] == "scalar":
                v = f["value"]
                self.data[f["name"]] = float(v) if f["dtype"] == "f64" else int(v)
            elif f["role"] == "item_param":                  # a nested level's item parameter: set per item
                self.data[f["name"]] = 0
            elif f["role"] == "import":                      # a nested level's import: set per policy and item
                self.data[f["name"]] = [0.0] * self.P
            else:
                m = meta[f["name"]]
                a = np.fromfile(os.path.join(input_dir, "data", f["name"] + ".bin"),
                                dtype="<f8" if m["dtype"] == "float64" else "<i8")
                self.data[f["name"]] = [float(x) for x in a] if f["dtype"] == "f64" else [int(x) for x in a]
        self.dfp = {f["name"]: self.var_fp(f["name"], f["name"] in set(sched.get("precision", {}).get("double", [])))
                    for f in sched["inputs"]["fields"]}
        for nm, fp in self.dfp.items():                      # data rounded to its precision once, on loading
            if fp == 32 and self.fields[nm]["dtype"] == "f64":
                v = self.data[nm]
                self.data[nm] = [np.float32(x) for x in v] if isinstance(v, list) else np.float32(v)
        self.pure = {f["name"]: f for f in sched["pure_functions"]}
        self.keyed = {f["name"]: f for f in sched["keyed_functions"]}
        self.ring_of = {c["name"]: (c["ring_depth"], c["ring_size"]) for c in sched["month"]["cells"] if "ring_depth" in c}
        # every body compiled once into Python closures
        self.c_const = [(c["name"], self.body(c)) for c in sched["constants"]]
        self.c_month = [(c["name"], c["delay"], self.body(c), self.ring_of.get(c["name"]), c["type"],
                         self.to(self.bfp(c))(0.0) if c["type"] == "f64" else {"i64": 0, "bool": False}[c["type"]])
                        for c in sched["month"]["cells"]]
        self.c_pure = {nm: self.body(f) for nm, f in self.pure.items()}
        # the discrete month cells (i64, bool): written per policy and month for the precision check
        self.discrete = [c["name"] for c in sched["month"]["cells"] if c["type"] in ("i64", "bool")]
        self.discrete_pos = {nm: j for j, nm in enumerate(self.discrete)}
        self.c_keyed = {nm: self.body(f) for nm, f in self.keyed.items()}

    # ---- precision ----------------------------------------------------------------------------------------
    def var_fp(self, name, declared_double):
        return 64 if self.prec == "f64" or (self.prec == "mixed" and declared_double) else 32

    def fp(self, n):
        """64 or 32 for a floating node (None otherwise): its precision in this build."""
        if n["type"] != "f64": return None
        if self.prec == "f64": return 64
        if self.prec == "f32": return 32
        return 64 if n.get("p") == "d" else 32

    def bfp(self, b):
        if b["type"] != "f64": return None
        if self.prec == "f64": return 64
        if self.prec == "f32": return 32
        return 64 if b.get("p") == "d" else 32

    @staticmethod
    def to(fp):
        return float if fp == 64 else np.float32

    def C(self, n, want):
        """The closure of child n, converted to precision `want` if it is floating and differs."""
        f = self.expr(n)
        have = self.fp(n)
        if have is None or want is None or have == want:
            return f
        cv = self.to(want)
        return lambda st, env: cv(f(st, env))

    # ---- statements -------------------------------------------------------------------------------------
    def body(self, fn):
        """A function (st, t, params) -> value for one body: locals start at zero, statements run in order, the
        first return gives the value; raise sets the RAISE flag and gives zero of the body's type."""
        bfp = self.bfp(fn)
        self._bfp = bfp
        zero = {"f64": self.to(bfp or 64)(0.0), "i64": 0, "bool": False}
        local0 = {l["name"]: zero[l["type"]] for l in fn["locals"]}
        stmts = self.stmts(fn["stmts"])
        z = zero[fn["type"]]

        def run(st, t, params):
            env = (dict(local0), dict(params), t)
            try:
                r = stmts(st, env)
            except Raised:
                return z
            return z if r is None else r[0]
        if fn.get("store") == "r" and self.prec == "mixed" and fn["type"] == "f64":
            return lambda st, t, params: np.float32(run(st, t, params))   # computed in double, stored in single
        return run

    def stmts(self, L):
        fs = [self.stmt(s) for s in L]

        def run(st, env):
            for f in fs:
                r = f(st, env)
                if r is not None:
                    return r
            return None
        return run

    def stmt(self, s):
        k = s["s"]
        if k == "let":                                   # assignment: rounded once to the body's precision
            x, nm = self.C(s["x"], self._bfp), s["name"]
            def f(st, env): env[0][nm] = x(st, env)
            return f
        if k == "set_param":
            x, nm = self.expr(s["x"]), s["name"]
            def f(st, env): env[1][nm] = x(st, env)
            return f
        if k == "if":
            c, a, b = self.expr(s["c"]), self.stmts(s["then"]), self.stmts(s["else"])
            return lambda st, env: a(st, env) if c(st, env) else b(st, env)
        if k == "return":
            x = self.C(s["x"], self._bfp)
            return lambda st, env: (x(st, env),)          # a 1-tuple: even a falsy value ends the body
        if k == "raise":
            cid = s["cell_id"]
            def f(st, env):
                st.err |= ERR["RAISE"]
                if st.err_cell == 0: st.err_cell = cid
                raise Raised()
            return f
        raise ValueError(f"statement {k}")

    # ---- expressions ------------------------------------------------------------------------------------
    def expr(self, n):
        op, ty = n["op"], n["type"]
        E = self.expr
        P = self.fp(n)                                   # this node's precision (None if not floating)
        cv = self.to(P) if P else None

        def F(k):                                        # a floating operand, converted to this node's precision
            return self.C(n[k], P)
        if op == "const":
            v = n["value"]
            if ty == "f64":
                v = float(v) if not isinstance(v, str) else {"nan": math.nan, "inf": math.inf, "-inf": -math.inf}[v]
                v = cv(v)                                # a literal is rounded to its operation's precision
            return lambda st, env: v
        if op == "local":
            nm = n["name"]; return lambda st, env: env[0][nm]
        if op == "param":
            nm = n["name"]; return lambda st, env: env[1][nm]
        if op == "month":
            return lambda st, env: env[2]
        if op == "cast":
            x, frm = E(n["x"]), n["x"]["type"]
            if ty == "f64": return lambda st, env: cv(int(x(st, env)))          # bool -> 0/1, i64 -> nearest
            if ty == "i64":
                if frm == "f64": return lambda st, env: f2i(float(x(st, env)))
                return lambda st, env: int(x(st, env))                          # bool -> 0/1
            raise ValueError("cast to bool is written as ne")
        if op in ("add", "sub", "mul"):
            a, b = (F("a"), F("b")) if P else (E(n["a"]), E(n["b"]))
            if ty == "f64":
                if op == "add": return lambda st, env: a(st, env) + b(st, env)
                if op == "sub": return lambda st, env: a(st, env) - b(st, env)
                return lambda st, env: a(st, env) * b(st, env)
            if op == "add": return lambda st, env: wrap(a(st, env) + b(st, env))
            if op == "sub": return lambda st, env: wrap(a(st, env) - b(st, env))
            return lambda st, env: wrap(a(st, env) * b(st, env))
        if op == "div":
            a, b = F("a"), F("b"); return lambda st, env: a(st, env) / b(st, env)
        if op == "div_checked":
            a, b = F("a"), F("b")
            z0 = cv(0.0)
            def f(st, env):
                x, y = a(st, env), b(st, env)
                if y == 0.0:
                    st.err |= ERR["DIV0"]; return z0
                return x / y
            return f
        if op in ("floordiv", "mod"):
            a, b = (F("a"), F("b")) if P else (E(n["a"]), E(n["b"]))
            fl = op == "floordiv"
            zero = cv(0.0) if P else 0
            def f(st, env):
                x, y = a(st, env), b(st, env)
                if y == 0:
                    st.err |= ERR["DIV0"]; return zero
                r = x // y if fl else x % y           # Python's own // and %: floor division, sign of the divisor
                return wrap(r) if ty == "i64" else r
            return f
        if op == "pow":
            if ty == "f64":
                a, b = F("a"), F("b")
                pw = pow_native if NATIVE else py_pow
                if P == 32: return lambda st, env: np.float32(pw(a(st, env), b(st, env), st, f32=True))
                return lambda st, env: pw(a(st, env), b(st, env), st)
            a, b = E(n["a"]), E(n["b"])
            return lambda st, env: ipow(a(st, env), b(st, env), st)
        if op == "neg":
            x = F("x") if P else E(n["x"])
            if ty == "f64": return lambda st, env: -x(st, env)
            return lambda st, env: wrap(-x(st, env))
        if op == "not":
            x = E(n["x"]); return lambda st, env: not x(st, env)
        if op == "and":
            xs = [E(a) for a in n["args"]]
            def f(st, env):
                for x in xs:
                    if not x(st, env): return False
                return True
            return f
        if op == "or":
            xs = [E(a) for a in n["args"]]
            def f(st, env):
                for x in xs:
                    if x(st, env): return True
                return False
            return f
        if op in ("eq", "ne", "lt", "le", "gt", "ge"):
            fa, fb = self.fp(n["a"]), self.fp(n["b"])
            w = max(fa, fb) if fa and fb else None        # compared in the wider of the two precisions
            a, b = self.C(n["a"], w), self.C(n["b"], w)
            return {"eq": lambda st, env: a(st, env) == b(st, env), "ne": lambda st, env: a(st, env) != b(st, env),
                    "lt": lambda st, env: a(st, env) < b(st, env), "le": lambda st, env: a(st, env) <= b(st, env),
                    "gt": lambda st, env: a(st, env) > b(st, env), "ge": lambda st, env: a(st, env) >= b(st, env)}[op]
        if op == "select":
            c = E(n["c"])
            a, b = (F("a"), F("b")) if P else (E(n["a"]), E(n["b"]))
            return lambda st, env: a(st, env) if c(st, env) else b(st, env)
        if op == "max":
            a, b = (F("a"), F("b")) if P else (E(n["a"]), E(n["b"]))
            def f(st, env):
                x, y = a(st, env), b(st, env)
                return y if y > x else x
            return f
        if op == "min":
            a, b = (F("a"), F("b")) if P else (E(n["a"]), E(n["b"]))
            def f(st, env):
                x, y = a(st, env), b(st, env)
                return y if y < x else x
            return f
        if op in ("expm1", "log1p"):          # the converter's stable forms (BACKEND-SPEC sections 6 and 6b): the
            x = F("x")                         # native functions; domain error and overflow give the native result
            if P == 32:
                f = np.expm1 if op == "expm1" else np.log1p
                return lambda st, env: np.float32(f(np.float32(x(st, env))))
            if op == "expm1":
                def em(st, env):
                    try:
                        return math.expm1(x(st, env))
                    except OverflowError:
                        return math.inf
                return em
            def lg(st, env):
                v = x(st, env)
                if v <= -1.0:
                    return -math.inf if v == -1.0 else math.nan
                return math.log1p(v)
            return lg
        if op == "abs":
            x = F("x") if P else E(n["x"])
            if ty == "f64": return lambda st, env: cv(math.fabs(x(st, env)))
            return lambda st, env: wrap(abs(x(st, env)))
        if op == "round_n":
            # f64 build: binary64 (exact decimal rounding, or native with --native-math). f32 build: in the build's own
            # precision, rint(x * 10^n) / 10^n in binary32 (BACKEND-SPEC 2a); --round-f64 keeps binary64 for comparison
            x, k = E(n["x"]), E(n["n"])
            rn = round_n_native if NATIVE else round_n
            if P == 32 and not ROUND64:
                def r32(st, env):
                    v, nn = np.float32(x(st, env)), k(st, env)
                    if v != v or np.isinf(v) or nn > 38: return v
                    if nn < 0:
                        st.err |= ERR["ROUND"]; return v
                    p10 = np.float32(10.0 ** nn)
                    return np.float32(np.rint(v * p10) / p10)
                return r32
            return lambda st, env: cv(rn(float(x(st, env)), k(st, env), st))
        if op == "round_i":
            x = E(n["x"]); return lambda st, env: round_i(float(x(st, env)), st)
        if op == "data_scalar":
            nm = n["name"]
            if self.fields[nm]["role"] == "item_param":      # read when evaluated: it changes per item
                return lambda st, env: self.data[nm]
            v = self.data[nm]; return lambda st, env: v
        if op == "data_policy":
            a = self.data[n["name"]]; return lambda st, env: a[st.row]
        if op == "data_table":
            nm = n["name"]
            a, shape, pp = self.data[nm], self.fields[nm]["shape"], n["per_policy"]
            idx = [E(i) for i in n["idx"]]
            dims = shape[1:] if pp else shape
            def f(st, env):
                off, stride = 0, 1
                for d, i in enumerate(idx):
                    off += stride * ix(i(st, env), dims[d], st)
                    stride *= dims[d]
                # column-major: a per-policy table's row is its first index, the policy's data row
                return a[st.row + shape[0] * off] if pp else a[off]
            return f
        if op == "const_ref":
            nm = n["name"]; return lambda st, env: st.k[nm]
        if op == "cur":
            nm = n["name"]; return lambda st, env: st.cur[nm]
        if op == "hist":
            nm, sh = n["name"], n["shift"]
            D, size = self.ring_of[nm]
            tt = E(n["t"])
            def f(st, env):
                lat = env[2] + sh - st.T0              # the latest month of nm computed so far, from the start
                m = tt(st, env) - st.T0
                if m < 0 or m > lat or lat - m > D:
                    st.err |= ERR["HIST"]; return st.ring[nm][0]
                return st.ring[nm][m & (size - 1)]
            return f
        if op == "call_pure":
            nm, cached = n["name"], n["cached"]
            tt = E(n["t"])
            args = [E(a) for a in n["args"]]
            pnames = self.pure[nm]["params"][1:]
            def f(st, env):
                fn = self.c_pure[nm]
                m = tt(st, env)
                if cached:
                    c = st.lz.get(nm)
                    if c is not None and c[0] == m: return c[1]
                v = fn(st, m, {p: a(st, env) for p, a in zip(pnames, args)})
                if cached: st.lz[nm] = (m, v)
                return v
            return f
        if op == "call_keyed":
            nm = n["name"]
            args = [E(a) for a in n["args"]]
            pnames = self.keyed[nm]["params"]
            def f(st, env):
                return self.c_keyed[nm](st, env[2], {p: a(st, env) for p, a in zip(pnames, args)})
            return f
        raise ValueError(f"node {op}")

    # ---- one policy ---------------------------------------------------------------------------------------
    def policy(self, row):
        """Results [Q][T] of the policy whose data row is `row`, and its error flags."""
        S, T = self.S, self.T
        st = Policy()
        st.row, st.k, st.cur, st.lz, st.err, st.err_cell, st.T0 = row, {}, {}, {}, 0, 0, 0
        st.ring = {nm: [z] * rs[1] for (nm, _, _, rs, ty, z) in self.c_month if rs}
        for nm, fn in self.c_const:                       # per-policy constants, in order, at month 0
            st.k[nm] = fn(st, 0, {})
        hz = st.k[S["horizon"]["constant"]]
        L = 0 if st.err else (f2i(float(hz)) if S["horizon"]["type"] == "f64" else int(hz))
        if L > T:
            st.err |= ERR["HORIZON"]; L = T
        st.L = L
        if "start" in S["month"]:                          # the month loop's first month (a constant)
            st.T0 = int(st.k[S["month"]["start"]["constant"]])
        self.last_L, self.last_T0 = L, st.T0
        out = [[0.0] * T for _ in self.Q]
        dpos = self.discrete_pos
        disc = [[0] * T for _ in dpos]
        dmax = S["month"]["max_delay"]
        zero = {"f64": 0.0, "i64": 0, "bool": False}
        qcell = [(q["index"], q["cell"], q["delay"]) for q in S["quantities"]]
        for t0 in range(st.T0, L + dmax):
            for nm, dl, fn, rs, ty, z in self.c_month:
                t = t0 - dl
                v = z
                if st.T0 <= t < L:
                    v = fn(st, t, {})
                    if rs: st.ring[nm][(t - st.T0) & (rs[1] - 1)] = v
                    j = dpos.get(nm)
                    if j is not None: disc[j][t] = int(v)
                st.cur[nm] = v
            for q, nm, dl in qcell:
                tq = t0 - dl
                if st.T0 <= tq < L:
                    out[q][tq] = float(st.cur[nm])
        self.last_discrete = disc
        return out, st.err, st.err_cell


def run_dv01(S, idir, book, out, prec="f64", double=None, compute_only=(), ops_double=()):
    """A schedule with a nested level (BACKEND-SPEC section 10; DV01): per policy, the policy level's months, then
    each valuation item from its imports; the report's sums over the book in policy index order."""
    lv = S["levels"][0]
    top = Interp(S, idir, prec, double, compute_only, ops_double)
    V = Interp(lv["schedule"], idir, prec, double, compute_only, ops_double)
    P = S["inputs"]["points"]
    N = P if book == "shipped" else 1050 if book == "twins1050" else int(book)
    row = (lambda n: n % 7) if book == "twins1050" else (lambda n: n % P)
    rep = S["report"]
    closes, curves = rep["closes"], rep["curves"]
    qi_top = {q: i for i, q in enumerate(top.Q)}
    qv = {q: i for i, q in enumerate(V.Q)}
    lpv, cfs, proj, errs = {}, {}, {}, []
    for r in sorted({row(n) for n in range(N)}):
        outA, e, ec = top.policy(r)
        if e: errs.append({"row": r, "level": "policy", "flags": e, "cell_id": ec})
        for ci, m in enumerate(closes):
            for imp in lv["imports"]:                          # captured at month m + 1
                V.data[imp["field"]][r] = outA[qi_top[imp["from_quantity"]]][m + 1]
            V.data["valuation_month"] = m
            for kk, k in enumerate(curves):
                V.data["shock"] = k
                outV, e, ec = V.policy(r)
                if e: errs.append({"row": r, "level": "valuation", "item": [m, k], "flags": e, "cell_id": ec})
                L, T0 = V.last_L, V.last_T0
                pv = outV[qv["pv_acc"]][L - 1] if L - 1 >= T0 else 0.0
                lpv[(r, ci, kk)] = -pv
                if k == -1:
                    cfs[(r, ci)] = outV[qv["net_cf"]]
                proj[r] = L
    nk = len(curves)
    lp = np.array([[[lpv[(row(n), ci, kk)] for kk in range(nk)] for ci in range(len(closes))] for n in range(N)])
    bpe = max(proj[row(n)] for n in range(N))
    price = V.c_keyed["mkt_price"]
    st = Policy(); st.row, st.k, st.cur, st.lz, st.err, st.err_cell, st.T0 = 0, {}, {}, {}, 0, 0, 0
    dv01 = np.zeros((len(closes), nk - 1)); cs01 = np.zeros((len(closes), nk - 1))
    for ci, m in enumerate(closes):
        base = 0.0
        for n in range(N): base += lp[n, ci, 0]
        if GPU_REDUCE and prec == "f32":                 # the f32 GPU kernel's net_cf partials (BACKEND-TASK section 3)
            cf = list(block_sum32(np.array([cfs[(row(n), ci)] for n in range(N)], dtype=np.float32)))
        else:
            cf = [0.0] * V.T
            for n in range(N):
                c = cfs[(row(n), ci)]
                for t in range(V.T): cf[t] += c[t]
        for kk in range(1, nk):
            s = 0.0
            for n in range(N): s += lp[n, ci, kk]
            dv01[ci, kk - 1] = base - s
            c = 0.0                                  # one route: sum of cf * (P_k - P_base), BACKEND-SPEC section 10
            for j in range(max(0, bpe - m - 1)):
                pk = float(price(st, 0, {"as_of": m + 1, "sh": curves[kk], "maturity_month": m + j + 2}))
                pb = float(price(st, 0, {"as_of": m + 1, "sh": -1, "maturity_month": m + j + 2}))
                c += cf[m + 1 + j] * (pk - pb)
            cs01[ci, kk - 1] = c
    os.makedirs(out, exist_ok=True)
    if GPU_REDUCE and prec == "f32":                     # device-order dv01: liability_pv block sums per (close, curve)
        dd = np.zeros_like(dv01)
        for ci in range(len(closes)):
            sums = block_sum32(lp[:, ci, :].astype(np.float32))
            dd[ci] = sums[0] - sums[1:]
        dd.astype("<f8").tofile(os.path.join(out, "dv01_device.bin"))
    lp.astype("<f8").tofile(os.path.join(out, "liability_pv.bin"))
    dv01.astype("<f8").tofile(os.path.join(out, "dv01.bin"))
    cs01.astype("<f8").tofile(os.path.join(out, "cs01.bin"))
    return {"policies": N, "distinct_rows": len(proj), "book_projection_end": bpe, "errors": errs[:3],
            "policies_with_errors": len(errs)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("schedule")
    ap.add_argument("--book", default="shipped", help="shipped, timing or a number of policies")
    ap.add_argument("--out", default=".")
    ap.add_argument("--inputs", default=None, help="the prepared inputs folder (default: the one the schedule names)")
    ap.add_argument("--prec", default="f64", choices=("f64", "f32", "mixed"))
    ap.add_argument("--double", default=None, help="mixed: comma-separated double set in place of the schedule's")
    ap.add_argument("--compute-only", default=None,
                    help="analysis only: bodies whose operations are all double, result stored in single (bounds a "
                         "numerically stable single-precision form)")
    ap.add_argument("--ops-double", default=None, help="analysis only: bodies whose operations are all double")
    ap.add_argument("--round-f64", action="store_true", help="f32 build: round_n in binary64 (the earlier rule)")
    ap.add_argument("--gpu-reduce", action="store_true",
                    help="f32 build: book totals (and DV01's cash-flow totals) as the GPU kernel reduces them: float32 "
                         "within blocks of 128, float64 across blocks")
    ap.add_argument("--native-math", action="store_true",
                    help="native round (half-even of the scaled value) and libm pow, as a back end may use")
    a = ap.parse_args()
    global NATIVE, ROUND64, GPU_REDUCE
    NATIVE, ROUND64, GPU_REDUCE = a.native_math, a.round_f64, a.gpu_reduce
    np.seterr(all="ignore")
    S = json.load(open(a.schedule))
    idir = a.inputs or os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(a.schedule)), S["inputs"]["dir"]))
    t0 = time.perf_counter()
    dbl = None if a.double is None else [x for x in a.double.split(",") if x]
    if "levels" in S:                                      # a nested model (DV01): its report
        lst = lambda v: [x for x in (v or "").split(",") if x]
        r = run_dv01(S, idir, a.book, a.out, a.prec, dbl, lst(a.compute_only), lst(a.ops_double))
        print(json.dumps({"schedule": os.path.basename(a.schedule), "book": a.book, "precision": a.prec, **r,
                          "seconds": round(time.perf_counter() - t0, 1)}))
        return
    it = Interp(S, idir, a.prec, dbl)
    P, T, NQ = it.P, it.T, len(it.Q)
    res = np.zeros((P, NQ, T))
    errs = []
    disc = np.zeros((P, len(it.discrete), T), dtype="<i8")
    for p in range(P):
        r, e, ec = it.policy(p)
        res[p] = np.array(r, dtype=np.float64)
        disc[p] = np.array(it.last_discrete, dtype=np.int64).reshape(len(it.discrete), T)
        if e: errs.append({"policy": p, "flags": e, "cell_id": ec})
    os.makedirs(a.out, exist_ok=True)
    if a.book == "shipped":
        path = os.path.join(a.out, S["check"]["shipped_out"])
        res.astype("<f8").tofile(path)
        disc.tofile(os.path.join(a.out, "discrete_shipped.bin"))   # [P][K][T] int64, K = schedule's discrete cells
        N = P
    else:
        N = S["inputs"]["timing_policies"] if a.book == "timing" else int(a.book)
        if GPU_REDUCE and a.prec == "f32":
            tot = block_sum32(res[np.arange(N) % P].astype(np.float32))
        else:
            tot = np.zeros((NQ, T))
            for n in range(N):                            # index order, as a back end sums its book
                tot += res[n % P]
        path = os.path.join(a.out, S["check"]["timing_out"] if a.book == "timing" else f"totals_{N}.bin")
        tot.astype("<f8").tofile(path)
    print(json.dumps({"schedule": os.path.basename(a.schedule), "book": a.book, "precision": a.prec,
                      "double": sorted(S.get("precision", {}).get("double", [])) if a.prec == "mixed" else None,
                      "policies": N, "out": path,
                      "policies_with_errors": len(errs), "first_error": errs[0] if errs else None,
                      "seconds": round(time.perf_counter() - t0, 1)}))


if __name__ == "__main__":
    main()
