"""Extended reference interpreter for the precision study (a subclass of the copied interp.py; nothing under
backends/ is changed).

Adds to the reference semantics (BACKEND-SPEC section 2a) only what the study needs:
  * body-level precision ("bodyprec"): every operation inside a named body runs in that body's precision (float32
    or float64); values read from other variables are converted on read. Used for single-site experiments: "only X
    in float32, the rest float64" and "everything float32 except X".
  * tracing: per policy/item, every floating month cell's value per month (and pure/keyed call results).
  * replay: a float32 run in which every variable reference reads the float64 trace (rounded to float32); the value
    a body then computes is "float32 result from float64 inputs", so (replay - f64) is the error injected there.
  * new node kinds: expm1, log1p, exp, log (field x); add_comp (Kahan/Neumaier compensated add into an
    accumulator; fields a, b, acc, kind); ff_* double-single helpers are in ff.py.
  * tangent mode (DV01 valuation level): floating values may be Dual numbers carrying d/d(shock_k) for the 12 key
    rates; mkt_price seeds the tangent at shock = -2.
  * operation counting per node kind.
"""
import math, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import interp as I                                      # the copied reference interpreter
from interp import Interp, Policy, ERR, f2i, py_pow, pow_native, Raised

np.seterr(all="ignore")
TANGENT_SHOCK = -2                                      # the item parameter `shock` of a tangent item
COUNT = {}                                              # op kind -> evaluations (when counting is on)
TCOUNT = {"elem_ops": 0}                                # tangent element operations


# ----------------------------------------------------------------------------- dual numbers (forward mode)
class Dual:
    """value v (np.float32 or float) and tangent d (np.ndarray[K] of the same precision, or None = zero)."""
    __slots__ = ("v", "d")
    __array_ufunc__ = None                              # numpy scalars defer to our reflected operators

    def __init__(self, v, d):
        self.v, self.d = v, d

    @staticmethod
    def parts(x):
        return (x.v, x.d) if isinstance(x, Dual) else (x, None)

    def _mk(v, d):
        return Dual(v, d) if d is not None else v

    def __add__(a, b):
        av, ad = Dual.parts(a); bv, bd = Dual.parts(b)
        d = ad if bd is None else bd if ad is None else ad + bd
        if ad is not None and bd is not None: TCOUNT["elem_ops"] += len(ad)
        return Dual._mk(av + bv, d)
    __radd__ = __add__

    def __sub__(a, b):
        av, ad = Dual.parts(a); bv, bd = Dual.parts(b)
        if bd is None: d = ad
        elif ad is None: d = -bd; TCOUNT["elem_ops"] += len(bd)
        else: d = ad - bd; TCOUNT["elem_ops"] += len(ad)
        return Dual._mk(av - bv, d)

    def __rsub__(a, b):
        return Dual.__sub__(b if isinstance(b, Dual) else Dual(b, None), a)

    def __mul__(a, b):
        av, ad = Dual.parts(a); bv, bd = Dual.parts(b)
        if ad is None and bd is None: d = None
        elif bd is None: d = ad * bv; TCOUNT["elem_ops"] += len(ad)
        elif ad is None: d = av * bd; TCOUNT["elem_ops"] += len(bd)
        else: d = ad * bv + av * bd; TCOUNT["elem_ops"] += 3 * len(ad)
        return Dual._mk(av * bv, d)
    __rmul__ = __mul__

    def __truediv__(a, b):
        av, ad = Dual.parts(a); bv, bd = Dual.parts(b)
        v = av / bv
        if bd is None:
            d = None if ad is None else ad / bv
            if ad is not None: TCOUNT["elem_ops"] += len(ad)
        else:
            d = (-v / bv) * bd if ad is None else (ad - v * bd) / bv
            TCOUNT["elem_ops"] += (1 if ad is None else 3) * len(bd)
        return Dual._mk(v, d)

    def __rtruediv__(a, b):
        return Dual.__truediv__(b if isinstance(b, Dual) else Dual(b, None), a)

    def __neg__(a):
        if a.d is not None: TCOUNT["elem_ops"] += len(a.d)
        return Dual._mk(-a.v, None if a.d is None else -a.d)

    def __float__(a): return float(a.v)
    def __int__(a): return int(a.v)
    def __lt__(a, b): return Dual.parts(a)[0] < Dual.parts(b)[0]
    def __le__(a, b): return Dual.parts(a)[0] <= Dual.parts(b)[0]
    def __gt__(a, b): return Dual.parts(a)[0] > Dual.parts(b)[0]
    def __ge__(a, b): return Dual.parts(a)[0] >= Dual.parts(b)[0]
    def __eq__(a, b): return Dual.parts(a)[0] == Dual.parts(b)[0]
    def __ne__(a, b): return Dual.parts(a)[0] != Dual.parts(b)[0]
    __hash__ = None


def dval(x):
    return x.v if isinstance(x, Dual) else x


def conv(fp):
    """Converter to float64 (fp 64) or float32 (32) that keeps a Dual's tangent (converted too)."""
    if fp == 64:
        def c(x):
            if isinstance(x, Dual):
                return Dual(float(x.v), None if x.d is None else x.d.astype(np.float64))
            return float(x)
    else:
        def c(x):
            if isinstance(x, Dual):
                return Dual(np.float32(x.v), None if x.d is None else x.d.astype(np.float32))
            return np.float32(x)
    return c


def d_unary(fn, dfn, x, cv):
    """f(x) for a Dual or plain x: fn on the value; tangent dfn(v, fx) * dx."""
    if isinstance(x, Dual):
        fx = cv(fn(x.v))
        if x.d is None: return fx
        TCOUNT["elem_ops"] += len(x.d)
        return Dual(fx, cv(dfn(x.v, fx)) * x.d)
    return cv(fn(x))


# ----------------------------------------------------------------------------- annotation: body-level precision
FLOAT = "f64"
ARITH = ("add", "sub", "mul", "div", "div_checked", "floordiv", "mod", "pow", "min", "max", "neg", "abs", "round_n",
         "expm1", "log1p", "exp", "log", "add_comp")
REF = ("const_ref", "cur", "hist", "call_pure", "call_keyed")


def annotate_body(S, single):
    """Body-level precision: bodies (constants, month cells, pure/keyed functions) named in `single` compute every
    floating operation in float32 ("r"); all others in float64 ("d"). A reference node carries its variable's
    precision; the interpreter converts it to the operation's precision on use. Data fields stay float64 storage
    and are converted on read. `single` = "ALL" means every body."""
    allb = single == "ALL"
    var = {}
    for sec in ("constants", "pure_functions", "keyed_functions"):
        for b in S[sec]:
            var[b["name"]] = "r" if (allb or b["name"] in single) else "d"
    for b in S["month"]["cells"]:
        var[b["name"]] = "r" if (allb or b["name"] in single) else "d"

    def walk(n, bp):
        if not (isinstance(n, dict) and "op" in n): return
        op = n["op"]
        if n["type"] == FLOAT:
            if op in REF: n["p"] = var[n["name"]]
            elif op in ("data_scalar", "data_policy", "data_table"): n["p"] = "r" if allb else "d"
            else: n["p"] = bp
        for k, v in n.items():
            if k in ("op", "type", "p", "name", "value", "per_policy", "shift", "cached"): continue
            if isinstance(v, dict): walk(v, bp)
            elif isinstance(v, list):
                for x in v: walk(x, bp)

    def stmts(L, bp):
        for s in L:
            for k in ("x", "c"):
                if k in s: walk(s[k], bp)
            if s["s"] == "if":
                stmts(s["then"], bp); stmts(s["else"], bp)

    for sec in ("constants", "pure_functions", "keyed_functions"):
        for b in S[sec]:
            b["p"] = var[b["name"]]; stmts(b["stmts"], b["p"])
    for b in S["month"]["cells"]:
        b["p"] = var[b["name"]]; stmts(b["stmts"], b["p"])
    S.setdefault("precision", {})["double"] = sorted(k for k, v in var.items() if v == "d")


# ----------------------------------------------------------------------------- the extended interpreter
class XPolicy:
    pass


class XInterp(Interp):
    def __init__(self, sched, input_dir, prec="f64", double=None, single=None, replay=None, tangent=False,
                 count=False, trace=False):
        """single: body-level precision (set of body names in float32, or "ALL"); prec is then 'mixed'.
        replay: a trace (from a float64 run with trace=True) to read every reference from (prec f32).
        tangent: Dual numbers through the valuation level (DV01)."""
        self.single, self.replay_tr, self.tangent, self.count, self.trace = single, None, tangent, count, trace
        self.rec_calls = trace
        if single is not None:
            annotate_body(sched, single)
            prec = "mixed"
            double = None
            self._skip_annotate = True
        else:
            self._skip_annotate = False
        self._replay_on = replay is not None
        import precision as PR
        saved = PR.annotate
        if self._skip_annotate:
            PR.annotate = lambda S, d=None: None          # keep the body-level annotation
        try:
            super().__init__(sched, input_dir, prec, double)
        finally:
            PR.annotate = saved

    # data fields: in body mode, every field is stored as float64 (converted on read) unless all-single
    def var_fp(self, name, declared_double):
        if self.single is not None:
            return 32 if self.single == "ALL" else 64
        return super().var_fp(name, declared_double)

    def to(self, fp):
        if self.tangent: return conv(fp)
        return float if fp == 64 else np.float32

    def C(self, n, want):
        f = self.expr(n)
        have = self.fp(n)
        if have is None or want is None or have == want:
            return f
        cv = self.to(want)
        return lambda st, env: cv(f(st, env))

    def _cnt(self, kind, f):
        if not self.count: return f
        def g(st, env):
            COUNT[kind] = COUNT.get(kind, 0) + 1
            return f(st, env)
        return g

    def expr(self, n):
        op, ty = n["op"], n["type"]
        P = self.fp(n)
        cv = self.to(P) if P else None
        if op in ("expm1", "log1p", "exp", "log"):
            x = self.C(n["x"], P)
            fn = {"expm1": math.expm1, "log1p": math.log1p, "exp": math.exp, "log": math.log}[op]
            f32 = {"expm1": np.expm1, "log1p": np.log1p, "exp": np.exp, "log": np.log}[op]
            dfn = {"expm1": lambda v, fx: fx + 1.0, "log1p": lambda v, fx: 1.0 / (1.0 + v),
                   "exp": lambda v, fx: fx, "log": lambda v, fx: 1.0 / v}[op]
            g = (lambda v: f32(np.float32(v))) if P == 32 else (lambda v: float(f32(float(v))))   # numpy: log1p(-1) = -inf
            return self._cnt(op + str(P), lambda st, env: d_unary(g, dfn, x(st, env), cv))
        if op == "add_comp":                            # compensated add into accumulator `acc`
            a, b, acc, kind = self.C(n["a"], P), self.C(n["b"], P), n["acc"], n.get("kind", "kahan")
            z = cv(0.0)
            def f(st, env):
                s, y = a(st, env), b(st, env)
                c = st.comp.get(acc, z)
                if kind == "kahan":                     # c holds the negative of the lost low part
                    y2 = y - c
                    t = s + y2
                    st.comp[acc] = (t - s) - y2
                    return t
                # Neumaier: running sum and lost parts kept apart; the value read is sum + lost parts
                if (acc, "s") in st.comp: s = st.comp[(acc, "s")]
                t = s + y
                if abs(dval(s)) >= abs(dval(y)): c = c + ((s - t) + y)
                else: c = c + ((y - t) + s)
                st.comp[acc] = c; st.comp[(acc, "s")] = t
                return t + c
            return self._cnt("add_comp" + str(P), f)
        if op == "comp_of":                             # the accumulator's compensation (Neumaier: add on read)
            acc = n["acc"]; z = cv(0.0)
            return lambda st, env: cv(st.comp.get(acc, z))
        if op == "pow" and ty == "f64" and self.tangent:
            a, b = self.C(n["a"], P), self.C(n["b"], P)
            def f(st, env):
                x, y = a(st, env), b(st, env)
                xv, xd = Dual.parts(x); yv, yd = Dual.parts(y)
                if P == 32: v = np.float32(py_pow(np.float32(xv), np.float32(yv), st, f32=True))
                else: v = py_pow(float(xv), float(yv), st)
                if xd is None and yd is None: return v
                d = None
                if xd is not None:
                    if xv == 0:                         # y * x ** (y - 1) at x = 0: 0 for y > 1, 1 for y = 1
                        coef = cv(1.0) if yv == 1 else cv(0.0)
                    else:
                        coef = cv(yv) * v / cv(xv)
                    d = coef * xd; TCOUNT["elem_ops"] += len(xd)
                if yd is not None:
                    dd = (v * cv(math.log(float(xv)))) * yd; TCOUNT["elem_ops"] += len(yd)
                    d = dd if d is None else d + dd
                return Dual(v, d)
            return self._cnt("pow" + str(P), f)
        if op == "abs" and ty == "f64" and self.tangent:
            x = self.C(n["x"], P)
            def f(st, env):
                v = x(st, env)
                return (-v if dval(v) < 0 else v) if isinstance(v, Dual) else cv(math.fabs(v))
            return f
        # ---- replay: every variable reference reads the float64 trace
        if self._replay_on and op in ("cur", "hist", "const_ref", "call_pure", "call_keyed") and ty == "f64":
            return self.replay_ref(n, cv)
        if op == "call_pure" and self.rec_calls:
            f = super().expr(n)
            nm = n["name"]; tt = self.expr(n["t"]); args = [self.expr(a) for a in n["args"]]
            def g(st, env):
                v = f(st, env)
                st.calls[(nm, tt(st, env), tuple(a(st, env) for a in args))] = v
                return v
            return g
        if op == "call_keyed" and self.tangent and n["name"] in ("mkt_price", "mkt_affected"):
            return self.tangent_market(n, cv)
        if op == "call_keyed" and self.rec_calls:
            f = super().expr(n)
            nm = n["name"]; args = [self.expr(a) for a in n["args"]]
            def g(st, env):
                v = f(st, env)
                st.calls[(nm, env[2], tuple(a(st, env) for a in args))] = v
                return v
            return g
        f = super().expr(n)
        if self.count and P and op in ARITH + ("select", "cast"):
            return self._cnt(op + str(P), f)
        return f

    # ---- replay of references from a float64 trace
    def replay_ref(self, n, cv):
        op, nm = n["op"], n.get("name")
        if op == "const_ref":
            return lambda st, env: cv(st.tr["const"][nm])
        if op == "cur":
            return lambda st, env: cv(st.tr["cur"][nm][st.t0])
        if op == "hist":
            tt = self.expr(n["t"])
            return lambda st, env: cv(st.tr["month"][nm][tt(st, env)])
        if op == "call_pure":
            tt = self.expr(n["t"]); args = [self.expr(a) for a in n["args"]]
            pnames = self.pure[nm]["params"][1:]
            def f(st, env):
                m = tt(st, env); av = tuple(a(st, env) for a in args)
                own = self.c_pure[nm](st, m, dict(zip(pnames, av)))      # recomputed in f32 from replayed inputs
                ref = st.tr["calls"][(nm, m, av)]
                st.inj.setdefault(nm, {})[m] = (float(own), float(ref))
                return cv(ref)
            return f
        args = [self.expr(a) for a in n["args"]]
        pnames = self.keyed[nm]["params"]
        def f(st, env):
            av = tuple(a(st, env) for a in args)
            own = self.c_keyed[nm](st, env[2], dict(zip(pnames, av)))
            ref = st.tr["calls"][(nm, env[2], av)]
            st.inj.setdefault(nm, {})[(env[2],) + av] = (float(own), float(ref))
            return cv(ref)
        return f

    # ---- tangent seeds: the shocked market price and its derivative in the 12 key-rate shocks at shock 0
    def tangent_market(self, n, cv):
        nm = n["name"]
        args = [self.expr(a) for a in n["args"]]
        km = [int(x) for x in self.data["shock_key_months"]]
        K = len(km)

        def weight(k, tenor):                           # mkt_shock_weight, exact in float64
            node = km[k]
            if tenor <= node:
                if k == 0: return 1.0
                left = km[k - 1]; return max(0.0, (tenor - left) / (node - left))
            if k == K - 1: return 1.0
            right = km[k + 1]; return max(0.0, (right - tenor) / (right - node))
        P = self.fp(n)
        dt = np.float32 if P == 32 else np.float64
        W = {}
        orig = super().expr(n)

        def f(st, env):
            av = [a(st, env) for a in args]
            if av[1] != TANGENT_SHOCK:
                return orig(st, env)
            if nm == "mkt_affected":
                return av[2] > av[0]
            as_of, _, mat = av
            base = cv(self.c_keyed["mkt_base_price"](st, env[2], {"as_of": as_of, "maturity_month": mat}))
            tenor = mat - as_of
            if tenor == 0: return base
            w = W.get(tenor)
            if w is None:
                w = W[tenor] = np.array([weight(k, tenor) for k in range(K)], dtype=dt)
            # dP/ds_k = -(tenor/12) * P ** (1 + 12/tenor) * w_k
            g = cv(-(cv(tenor) / cv(12.0))) * cv(np.power(dt(base), dt(1.0) + dt(12.0) / dt(tenor)))
            TCOUNT["elem_ops"] += K
            return Dual(base, g * w)
        return f

    def tangent_price(self, as_of, mat):
        """d mkt_price(as_of, k, mat) / d s_k at s = 0 for the 12 keys, float64 array (for the report's cs01)."""
        km = [int(x) for x in self.data["shock_key_months"]]
        K = len(km); tenor = mat - as_of
        if tenor == 0: return np.zeros(K)
        def weight(k):
            node = km[k]
            if tenor <= node:
                if k == 0: return 1.0
                left = km[k - 1]; return max(0.0, (tenor - left) / (node - left))
            if k == K - 1: return 1.0
            right = km[k + 1]; return max(0.0, (right - tenor) / (right - node))
        st = XPolicy(); st.err = 0; st.tr = None
        P = 32 if self.prec == "f32" or (self.single == "ALL") else 64
        dt = np.float32 if P == 32 else np.float64
        base = dt(float(self.c_keyed["mkt_base_price"](st, 0, {"as_of": as_of, "maturity_month": mat})))
        g = dt(-(dt(tenor) / dt(12.0))) * np.power(base, dt(1.0) + dt(12.0) / dt(tenor))
        return np.array([float(g * dt(weight(k))) for k in range(K)])

    # ---- one policy (as Interp.policy, with tracing, replay state and compensation state)
    def policy(self, row, tr=None):
        S, T = self.S, self.T
        st = XPolicy()
        st.row, st.k, st.cur, st.lz, st.err, st.err_cell, st.T0 = row, {}, {}, {}, 0, 0, 0
        st.comp, st.calls, st.inj, st.tr, st.t0 = {}, {}, {}, tr, 0
        st.ring = {nm: [z] * rs[1] for (nm, _, _, rs, ty, z) in self.c_month if rs}
        for nm, fn in self.c_const:
            st.k[nm] = fn(st, 0, {})
        hz = st.k[S["horizon"]["constant"]]
        L = 0 if st.err else (f2i(float(hz)) if S["horizon"]["type"] == "f64" else int(hz))
        if L > T:
            st.err |= ERR["HORIZON"]; L = T
        st.L = L
        if "start" in S["month"]:
            st.T0 = int(st.k[S["month"]["start"]["constant"]])
        self.last_L, self.last_T0 = L, st.T0
        out = [[0.0] * T for _ in self.Q]
        dpos = self.discrete_pos
        disc = [[0] * T for _ in dpos]
        dmax = S["month"]["max_delay"]
        qcell = [(q["index"], q["cell"], q["delay"]) for q in S["quantities"]]
        rec = self.trace or tr is not None
        if rec:
            curtr = {nm: {} for (nm, *_r) in self.c_month}
            montr = {nm: {} for (nm, *_r) in self.c_month}
        for t0 in range(st.T0, L + dmax):
            st.t0 = t0
            for nm, dl, fn, rs, ty, z in self.c_month:
                t = t0 - dl
                v = z
                if st.T0 <= t < L:
                    v = fn(st, t, {})
                    if rs: st.ring[nm][(t - st.T0) & (rs[1] - 1)] = v
                    j = dpos.get(nm)
                    if j is not None: disc[j][t] = int(v)
                    if rec: montr[nm][t] = v
                st.cur[nm] = v
                if rec: curtr[nm][t0] = v
            for q, nm, dl in qcell:
                tq = t0 - dl
                if st.T0 <= tq < L:
                    out[q][tq] = st.cur[nm] if self.tangent else float(dval(st.cur[nm]))
        self.last_discrete = disc
        if rec:
            self.last_trace = {"const": dict(st.k), "cur": curtr, "month": montr, "calls": dict(st.calls),
                               "inj": st.inj, "L": L, "T0": st.T0}
        return out, st.err, st.err_cell
