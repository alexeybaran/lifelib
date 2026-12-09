"""Find every reference a Cell instance makes to a time Cell and the month it reads, relative to its own month t.

An abstract interpretation over integer affine forms: a value is  sum(c_s * s) + r  with rational coefficients c_s
over symbols s (the time parameter, and the integer constant-per-policy Cells such as duration_mth_init) and a
remainder r in an interval [lo, hi]. Integer floor division and modulo by a constant k are exact on known
multiples of k and otherwise widen the interval by at most (k-1)/k (floor(x/k) lies in [x/k - (k-1)/k, x/k] for an
integer x). Tests of the form `X % k == 0` record that X is a multiple of k inside the branch. Anything else
(products of two non-constant values, division by a non-constant, float values) is TOP (unknown).

Calls to integer time Cells (duration_mth(t), policy_year(t)) are interpreted through their bodies, so the
month a reference reads is known in terms of t. Calls to keyed Cells (an argument other than the month, such as a
policy year) are interpreted at the call site with the argument's abstract value, and the references inside are
recorded as references of the caller: they are resolved relative to the caller's month."""
import ast
from fractions import Fraction as Fr
from .model import TIME, CONST, KEYED, I, B

INF = None


class Aff:
    __slots__ = ("c", "lo", "hi")

    def __init__(self, c=None, lo=Fr(0), hi=Fr(0)):
        self.c = {k: v for k, v in (c or {}).items() if v != 0}
        self.lo, self.hi = lo, hi

    def key(self):
        return (tuple(sorted(self.c.items())), self.lo, self.hi)

    def __eq__(self, o):
        return isinstance(o, Aff) and self.key() == o.key()

    def __hash__(self):
        return hash(self.key())

    def is_const(self):
        return not self.c and self.lo is not None and self.lo == self.hi

    def __repr__(self):
        terms = [f"{v}*{k}" if v != 1 else k for k, v in sorted(self.c.items())]
        return " + ".join(terms + [f"[{self.lo}, {self.hi}]"])


def const(v): return Aff({}, Fr(v), Fr(v))
def sym(s): return Aff({s: Fr(1)})


def _add_b(a, b):
    return None if a is None or b is None else a + b


def add(a, b):
    if a is None or b is None: return None
    c = dict(a.c)
    for k, v in b.c.items(): c[k] = c.get(k, 0) + v
    return Aff(c, _add_b(a.lo, b.lo), _add_b(a.hi, b.hi))


def scale(a, k):
    if a is None: return None
    k = Fr(k)
    lo = None if a.lo is None else a.lo * k
    hi = None if a.hi is None else a.hi * k
    if k < 0: lo, hi = hi, lo
    return Aff({s: v * k for s, v in a.c.items()}, lo, hi)


def neg(a): return scale(a, -1)
def sub(a, b): return add(a, neg(b))


def mul(a, b):
    if a is None or b is None: return None
    if a.is_const(): return scale(b, a.lo)
    if b.is_const(): return scale(a, b.lo)
    return None


def floordiv(a, b, facts):
    if a is None or b is None or not b.is_const() or b.lo == 0 or b.lo.denominator != 1: return None
    k = b.lo
    if a.is_const():
        return const(a.lo // k)
    if k < 0: return None
    if (a, k) in facts:
        return scale(a, Fr(1) / k)
    s = scale(a, Fr(1) / k)
    lo = None if s.lo is None else s.lo - (k - 1) / k
    return Aff(s.c, lo, s.hi)


def mod(a, b, facts):
    if a is None or b is None or not b.is_const() or b.lo.denominator != 1 or b.lo <= 0: return None
    k = b.lo
    if a.is_const(): return const(a.lo % k)
    if (a, k) in facts: return const(0)
    return Aff({}, Fr(0), k - 1)


def join(a, b):
    if a is None or b is None: return None
    if a.c != b.c: return None
    lo = None if a.lo is None or b.lo is None else min(a.lo, b.lo)
    hi = None if a.hi is None or b.hi is None else max(a.hi, b.hi)
    return Aff(a.c, lo, hi)


def _one_sided(a, b, upper):
    """min / max of a month form (coefficient 1 on one symbol, the month) and anything else: only one side is known,
    min(a, b) <= a and max(a, b) >= a (the other side is left open: a declared bound may close it)."""
    for x in (a, b):
        if x is not None and len(x.c) == 1 and list(x.c.values())[0] == 1:
            return Aff(x.c, None, x.hi) if upper else Aff(x.c, x.lo, None)
    return None


def amin(a, b):
    if a is not None and b is not None and a.c != b.c: return _one_sided(a, b, True)
    if a is None or b is None or a.c != b.c: return None
    lo = None if a.lo is None or b.lo is None else min(a.lo, b.lo)
    hi = min(x for x in (a.hi, b.hi) if x is not None) if (a.hi is not None or b.hi is not None) else None
    return Aff(a.c, lo, hi)


def amax(a, b):
    if a is not None and b is not None and a.c != b.c: return _one_sided(a, b, False)
    if a is None or b is None or a.c != b.c: return None
    hi = None if a.hi is None or b.hi is None else max(a.hi, b.hi)
    lo = max(x for x in (a.lo, b.lo) if x is not None) if (a.lo is not None or b.lo is not None) else None
    return Aff(a.c, lo, hi)


class Ref:
    """One reference from an instance to a time Cell instance (or constant Cell), with the month it reads."""

    def __init__(self, callee, when, node, via):
        self.callee, self.when, self.node, self.via = callee, when, node, via
        self.offset = None            # (lo, hi) months relative to t, or None when not of the form t + [lo, hi]
        self.mode = None              # cur | hist | func | const


class Analyzer:
    def __init__(self, model, insts):
        self.m, self.insts = model, insts
        self.tp = model.time_param

    def analyse(self, inst):
        """References of `inst`, each with the abstract month it reads."""
        refs = []
        env = {}
        if inst.kind == TIME:
            env[self.tp] = sym(self.tp)
        elif inst.kind == KEYED:
            for p in inst.cell.params:
                env[p] = sym("@" + p)
        self.block(inst.fdef.body, env, frozenset(), refs, [], depth=0, via=None)
        return refs

    # ---- statements
    def block(self, stmts, env, facts, refs, rets, depth, via):
        for s in stmts:
            if isinstance(s, ast.Return):
                rets.append(self.ev(s.value, env, facts, refs, depth, via) if s.value is not None else None)
            elif isinstance(s, ast.Assign):
                v = self.ev(s.value, env, facts, refs, depth, via)
                for tg in s.targets:
                    env[tg.id] = v
            elif isinstance(s, ast.If):
                self.ev(s.test, env, facts, refs, depth, via)
                tf = facts | self.test_facts(s.test, env, facts, depth)
                e1, e2 = dict(env), dict(env)
                self.block(s.body, e1, tf, refs, rets, depth, via)
                self.block(s.orelse, e2, facts, refs, rets, depth, via)
                for k in set(e1) | set(e2):
                    env[k] = join(e1.get(k), e2.get(k)) if k in e1 and k in e2 else None
            elif isinstance(s, ast.Raise):
                pass
            elif isinstance(s, ast.Expr):
                self.ev(s.value, env, facts, refs, depth, via)

    def test_facts(self, test, env, facts, depth):
        out = set()
        if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
            for v in test.values:
                out |= self.test_facts(v, env, facts, depth)
        elif isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
            l, r = test.left, test.comparators[0]
            for x, y in ((l, r), (r, l)):
                if isinstance(y, ast.Constant) and y.value == 0 and isinstance(x, ast.BinOp) \
                        and isinstance(x.op, ast.Mod):
                    a = self.ev(x.left, env, facts, None, depth, None)
                    k = self.ev(x.right, env, facts, None, depth, None)
                    if a is not None and k is not None and k.is_const():
                        out.add((a, k.lo))
        return out

    # ---- expressions (refs=None: evaluate the value only, do not record references)
    def ev(self, n, env, facts, refs, depth, via):
        E = lambda x: self.ev(x, env, facts, refs, depth, via)
        if isinstance(n, ast.Constant):
            v = n.value
            if isinstance(v, bool): return const(int(v))
            if isinstance(v, int): return const(v)
            return None
        if isinstance(n, ast.Name):
            return env.get(n.id)
        if isinstance(n, ast.BinOp):
            a, b = E(n.left), E(n.right)
            op = type(n.op)
            if op is ast.Add: return add(a, b)
            if op is ast.Sub: return sub(a, b)
            if op is ast.Mult: return mul(a, b)
            if op is ast.FloorDiv: return floordiv(a, b, facts)
            if op is ast.Mod: return mod(a, b, facts)
            return None
        if isinstance(n, ast.UnaryOp):
            a = E(n.operand)
            if isinstance(n.op, ast.USub): return neg(a)
            if isinstance(n.op, ast.UAdd): return a
            return None
        if isinstance(n, ast.IfExp):
            E(n.test)
            tf = facts | self.test_facts(n.test, env, facts, depth)
            a = self.ev(n.body, env, tf, refs, depth, via)
            b = E(n.orelse)
            return join(a, b)
        if isinstance(n, (ast.BoolOp, ast.Compare)):
            for c in ast.iter_child_nodes(n):
                if isinstance(c, ast.expr): E(c)
            return None
        if isinstance(n, ast.Subscript):
            E(n.value); E(n.slice)
            return None
        if isinstance(n, ast.Tuple):
            for e in n.elts: E(e)
            return None
        if isinstance(n, ast.JoinedStr):
            return None                                   # message text of a raise: no references recorded
        if isinstance(n, ast.FormattedValue):
            return None
        if isinstance(n, ast.Call):
            args = [E(a) for a in n.args]
            f = n.func
            if isinstance(f, ast.Name):
                if f.id == "int" and args: return args[0]
                if f.id == "min" and len(args) == 2: return amin(*args)
                if f.id == "max" and len(args) == 2: return amax(*args)
                k = getattr(n, "_inst", None)
                if k is not None:
                    return self.call(n, self.insts[k], args, env, facts, refs, depth, via)
            return None
        for c in ast.iter_child_nodes(n):
            if isinstance(c, ast.expr): E(c)
        return None

    def call(self, n, callee, args, env, facts, refs, depth, via):
        if callee.kind == CONST:
            if refs is not None:
                refs.append(Ref(callee.key, None, n, via))
            return sym(callee.cell.name) if callee.type in (I, B) else None
        if callee.kind == TIME:
            when = args[0] if args else None
            if refs is not None:
                refs.append(Ref(callee.key, when, n, via))
            if callee.type in (I, B) and depth < 12:
                return self.inline_value(callee, {callee.cell.params[0]: when}, facts, depth)
            return None
        # keyed: interpret the body at the call site, recording its references as the caller's
        if depth >= 12:
            return None
        cenv = {p: a for p, a in zip(callee.cell.params, args)}
        if self.tp not in cenv and self.tp in env:
            pass
        rets = []
        self.block(callee.fdef.body, cenv, facts, refs, rets, depth + 1, via or callee.key)
        r = rets[0] if rets else None
        for x in rets[1:]: r = join(r, x)
        return r if callee.type in (I, B) else None

    def inline_value(self, callee, env, facts, depth):
        rets = []
        self.block(callee.fdef.body, dict(env), facts, None, rets, depth + 1, None)
        if not rets: return None
        r = rets[0]
        for x in rets[1:]: r = join(r, x)
        return r


def offset_of(when, tp):
    """(lo, hi) months relative to t when `when` is t + [lo, hi] with integer bounds, else None."""
    if when is None or when.c != {tp: 1}:
        return None
    import math
    lo = None if when.lo is None else math.floor(when.lo)
    hi = None if when.hi is None else math.ceil(when.hi)
    return (lo, hi)
