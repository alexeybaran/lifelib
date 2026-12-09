"""relproj: a miniature of the proposed model layer (experiment, about 250 lines).

A model is a set of variables, each a small Python function of t that states one relationship,
for example  x(t) = x(t-1) + y(t).  Nobody writes the month loop or the order of calculation.
The same source runs two ways:

  live     the functions are called with a concrete t and memoised (like modelx). Slow, and
           every value can be read afterwards: m.live(inputs).value("price", t=12)
  traced   each function is called once with a symbolic t. The result is an expression graph.
           The graph is checked (unknown names, cycles inside a month), put in calculation
           order, and written as a plan that the native engine executes over whole vectors
           of instruments, on all cores. No compiler runs when the model changes.

Straightforward calculations (discount tables, bond prices) are not relationships: they are
direct code ("kernels"), called once per month with whole arrays.
"""
import math
import numpy as np

KMAX = 360
SPR = (0.002, 0.006, 0.012, 0.025)


# ---------------------------------------------------------------- expressions (traced mode)
class Expr:
    __slots__ = ("op", "args", "kind")

    def __init__(self, op, args, kind):
        self.op, self.args, self.kind = op, args, kind

    def _bin(self, other, op, swap=False):
        other = as_expr(other)
        a, b = (other, self) if swap else (self, other)
        return Expr(op, (a, b), "vec" if "vec" in (a.kind, b.kind) else "scalar")

    def __add__(self, o): return self._bin(o, "add")
    def __radd__(self, o): return self._bin(o, "add", True)
    def __sub__(self, o): return self._bin(o, "sub")
    def __rsub__(self, o): return self._bin(o, "sub", True)
    def __mul__(self, o): return self._bin(o, "mul")
    def __rmul__(self, o): return self._bin(o, "mul", True)
    def __truediv__(self, o): return self._bin(o, "div")
    def __rtruediv__(self, o): return self._bin(o, "div", True)
    def __neg__(self): return as_expr(0.0)._bin(self, "sub")
    def __lt__(self, o): return self._bin(o, "lt")
    def __gt__(self, o): return self._bin(o, "gt")
    def __eq__(self, o): return self._bin(o, "eq")
    def __and__(self, o): return self._bin(o, "and")
    __hash__ = object.__hash__

    def __bool__(self):
        raise TypeError("a model value cannot be used in a Python 'if'; use where(cond, a, b)")


def as_expr(x):
    return x if isinstance(x, Expr) else Expr("const", (float(x),), "scalar")


class Time:
    """Symbolic month. Supports t-1, t, and the test t == 0 (to state the opening value)."""
    def __init__(self, zero, off=0):
        self.zero, self.off = zero, off

    def __sub__(self, k): return Time(self.zero, self.off - k)
    def __add__(self, k): return Time(self.zero, self.off + k)

    def __eq__(self, k):
        if k != 0 or self.off != 0:
            raise TypeError("only 't == 0' is supported on the time argument")
        return self.zero


def _sym(*xs):
    return any(isinstance(x, Expr) for x in xs)


# ---------------------------------------------------------------- operations usable in formulas
def where(c, a, b):
    if _sym(c, a, b):
        c, a, b = as_expr(c), as_expr(a), as_expr(b)
        return Expr("where", (c, a, b), "vec" if "vec" in (c.kind, a.kind, b.kind) else "scalar")
    return np.where(c, a, b)


def minimum(a, b):
    return as_expr(a)._bin(b, "min") if _sym(a, b) else np.minimum(a, b)


def maximum(a, b):
    return as_expr(a)._bin(b, "max") if _sym(a, b) else np.maximum(a, b)


def mod_eq(a, k, r):
    return Expr("modeq", (a, k, r), a.kind) if _sym(a) else (np.asarray(a) % k == r)


def sum_over(a):
    """Sum over the instruments, in index order (the numerical contract)."""
    if _sym(a):
        return Expr("sum", (a,), "scalar")
    s = 0.0
    for x in np.asarray(a, dtype=float).tolist():
        s += x
    return s


# ---------------------------------------------------------------- direct code (kernels)
def discount_tables(rate, shape):
    """4 x 361 discount factors of one month. Direct code, not a relationship."""
    if _sym(rate):
        return Expr("dftab", (rate, shape), "tab")
    return [[math.exp(-(rate + shape[k] + SPR[b]) * (k / 12.0)) for k in range(KMAX + 1)] for b in range(4)]


def bond_price(tab, bucket, coupon, months):
    if _sym(tab, coupon, months):
        return Expr("price", (tab, bucket, as_expr(coupon), months), "vec")
    out = np.empty(len(bucket))
    for i, (b, c, m) in enumerate(zip(bucket.tolist(), np.asarray(coupon).tolist(), np.asarray(months).tolist())):
        d, a, k = tab[int(b)], 0.0, int(m)
        while k > 0:
            a += d[k]
            k -= 6
        out[i] = c * 0.5 * a + d[int(m)]
    return out


def par_coupon(tab, bucket, tenor, only=None):
    """Par coupon of a new bond. `only` is a mask: instruments outside it get 0 and cost nothing."""
    if _sym(tab):
        return Expr("par", (tab, bucket, tenor, as_expr(1.0) if only is None else only), "vec")
    out = np.zeros(len(bucket))
    mask = np.ones(len(bucket), bool) if only is None else np.asarray(only, bool)
    for i, (b, ten) in enumerate(zip(bucket.tolist(), tenor.tolist())):
        if not mask[i]:
            continue
        d, a = tab[int(b)], 0.0
        for k in range(6, int(ten) + 1, 6):
            a += d[k]
        out[i] = 2.0 * (1.0 - d[int(ten)]) / a
    return out


# ---------------------------------------------------------------- the model object
class Var:
    def __init__(self, model, fn, kind):
        self.model, self.fn, self.name, self.kind = model, fn, fn.__name__, kind

    def __call__(self, t):
        m = self.model
        if isinstance(t, Time):                         # traced mode: record the dependency
            if t.off not in (0, -1):
                raise ValueError(f"{m._tracing}: {self.name}(t{t.off:+d}) is outside the window t-1..t")
            if t.zero and t.off == -1:
                raise ValueError(f"{m._tracing}(0) needs {self.name}(-1), which does not exist")
            if t.off == -1:
                m._state.add(self.name)                 # carried from month to month
            else:
                m._trace(self.name, t.zero)             # must be calculated first: gives the order
            return Expr("ref", (self.name, t.off), self.kind)
        key = (self.name, t)                            # live mode: memoised recursion
        if key not in m._memo:
            m._memo[key] = self.fn(t)
        return m._memo[key]


class Input:
    """A model input: an array per instrument, a scalar, or auxiliary data for a kernel."""
    def __init__(self, model, name, kind):
        self.model, self.name, self.kind = model, name, kind

    def __call__(self):
        if self.model._live is None:
            return Expr("in", (self.name,), self.kind)
        return self.model._live[self.name]


class Series:
    """A scalar per month given from outside (a scenario path, a liability cash flow)."""
    def __init__(self, model, name):
        self.model, self.name = model, name

    def __call__(self, t):
        if isinstance(t, Time):
            if t.off != 0:
                raise ValueError(f"series {self.name} is read at t only")
            return Expr("ser", (self.name,), "scalar")
        return self.model._live[self.name][t]


class Model:
    def __init__(self, name):
        self.name, self.vars, self.inputs, self.series = name, {}, {}, {}
        self._memo, self._live = {}, None

    # ---- declaring variables: the decorator states what the variable is indexed by
    def _decl(self, kind):
        def deco(fn):
            v = Var(self, fn, kind)
            self.vars[v.name] = v
            return v
        return deco

    @property
    def per_instrument(self): return self._decl("vec")
    @property
    def total(self): return self._decl("scalar")
    @property
    def table(self): return self._decl("tab")

    def input(self, name, kind="vec"):
        self.inputs[name] = Input(self, name, kind)
        return self.inputs[name]

    def time_series(self, name):
        self.series[name] = Series(self, name)
        return self.series[name]

    # ---- live mode
    def live(self, inputs):
        self._live, self._memo = inputs, {}
        return self

    def value(self, name, t):
        for u in range(1, t):                           # walk forward so recursion stays shallow
            self.vars[name](u)
        return self.vars[name](t)

    # ---- traced mode
    def _trace(self, name, zero):
        store, order = (self._init, self._init_order) if zero else (self._step, self._order)
        if name in store:
            return
        if (name, zero) in self._active:
            chain = " -> ".join(n for n, _ in self._active) + " -> " + name
            raise ValueError(f"circular definition within one month: {chain}")
        self._active.append((name, zero))
        saved, self._tracing = self._tracing, name
        store[name] = as_expr(self.vars[name].fn(Time(zero)))
        order.append(name)
        self._tracing = saved
        self._active.pop()

    def compile(self, outputs):
        """Trace every variable once, check the graph, and return the plan as text."""
        self._live = None
        self._active, self._tracing, self._state = [], None, set()
        self._step, self._order, self._init, self._init_order = {}, [], {}, []
        for name in self.vars:
            self._trace(name, False)
        for name in sorted(self._state):
            self._trace(name, True)
        names = list(self.vars)
        idx = {n: i for i, n in enumerate(names)}
        in_idx = {n: i for i, n in enumerate(self.inputs)}
        se_idx = {n: i for i, n in enumerate(self.series)}
        lines = ["vars " + " ".join(names),
                 "kinds " + " ".join(self.vars[n].kind for n in names),
                 "inputs " + " ".join(self.inputs), "series " + " ".join(self.series),
                 "outputs " + " ".join(str(idx[o]) for o in outputs)]

        def emit(tag, name, e):
            code = []

            def src(x):
                if x.op == "const": return f"k{x.args[0]!r}"
                if x.op == "ref": return ("p" if x.args[1] == -1 else "c") + str(idx[x.args[0]])
                if x.op == "in": return f"i{in_idx[x.args[0]]}"
                if x.op == "ser": return f"s{se_idx[x.args[0]]}"
                ops = [src(a) if isinstance(a, Expr) else f"n{a}" for a in x.args]
                code.append(f"{x.op} " + " ".join(ops))
                return f"r{len(code) - 1}"
            last = src(e)
            if not code or last != f"r{len(code) - 1}":
                code.append(f"copy {last}")
            lines.append(f"{tag} {idx[name]} {len(code)}")
            lines.extend(code)
        for n in self._init_order:
            emit("init", n, self._init[n])
        for n in self._order:
            emit("step", n, self._step[n])
        return "\n".join(lines) + "\n"

    def order(self):
        return list(self._order)
