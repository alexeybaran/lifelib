"""Evaluate integer Cell indices as ISL sets, including floors and congruences.

Symbols (the projection clock, policy constants and helper parameters) are
ISL parameters. A value is a set of possible integers for each parameter
tuple. Unknown values stay unknown, except for one-sided bounds and min/max.
"""
import ast
from functools import lru_cache

import islpy as isl
from .model import TIME, CONST, KEYED, I, B


@lru_cache(maxsize=256)
def const(v):
    return isl.Set.universe(isl.Space.set_alloc(isl.DEFAULT_CONTEXT, 0, 1)).fix_val(
        isl.dim_type.set, 0, v)


@lru_cache(maxsize=256)
def sym(name):
    # Use disjoint, parser-safe identifiers even with Unicode Cell names.
    var = 'p' + name.encode().hex()
    return isl.Set(f'[{var}] -> {{ [{var}] }}')


def integer(a):
    if a is not None:
        v = a.plain_get_val_if_fixed(isl.dim_type.set, 0)
        if v.is_int():
            return v.to_python()


@lru_cache(maxsize=256)
def relation(predicate):
    return isl.Map('{ [x] -> [y] : ' + predicate + ' }')


def add(a, b):
    if a is not None and b is not None:
        a = a.align_params(b.space)
        return a.sum(b.align_params(a.space))


def neg(a):
    return None if a is None else a.neg()


def sub(a, b):
    return add(a, neg(b))


def mul(a, b):
    if a is not None and b is not None:
        for x, y in ((a, b), (b, a)):
            k = integer(y)
            if k is not None:
                return x.apply(relation(f'y = {k}x'))


def floordiv(a, b, facts):
    k = integer(b)
    if a is not None and k and k > 0:
        return a.apply(relation(f'y = floor(x/{k})'))


def mod(a, b, facts):
    k = integer(b)
    if a is not None and k and k > 0:
        return a.apply(relation(f'y = x mod {k}'))


def join(a, b):
    if a is not None and b is not None:
        value = a.union(b).coalesce()
        # Limit growth at data-dependent branch joins. A hull can only
        # widen the set of possible reads.
        return value.simple_hull().to_set() if value.n_basic_set() > 8 else value


def between(lo, hi):
    if lo is not None and hi is not None:
        return lo.apply(relation('x <= y')).intersect(hi.apply(relation('x >= y')))


def extremum(a, b, op):
    if a is None or b is None:
        known = a if b is None else b
        return None if known is None else known.apply(relation(f'y {op} x'))
    return a.flat_product(b).apply(isl.Map(
        '{ [x, y] -> [z] : (z = x or z = y) and z ' + op + ' x and z ' + op + ' y }'))


def offset_of(when, tp):
    if when is not None:
        delta = sub(when, sym(tp))
        if not delta.is_empty():
            lo, hi = delta.dim_min_val(0), delta.dim_max_val(0)
            return (lo.to_python() if lo.is_int() else None,
                    hi.to_python() if hi.is_int() else None)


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
        self.keyed_calls, self.inline_values = {}, {}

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
                    if a is not None and (divisor := integer(k)) and divisor > 0:
                        zero = a.intersect(isl.Set(f'{{ [x] : x mod {divisor} = 0 }}'))
                        out.add(zero.params())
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
                if f.id == "min" and len(args) == 2: return extremum(*args, '<=')
                if f.id == "max" and len(args) == 2: return extremum(*args, '>=')
                k = getattr(n, "_inst", None)
                if k is not None:
                    return self.call(n, self.insts[k], args, env, facts, refs, depth, via)
            return None
        for c in ast.iter_child_nodes(n):
            if isinstance(c, ast.expr): E(c)
        return None

    def inline_value(self, callee, env, facts, depth):
        key = (callee.key, tuple(sorted(env.items())), facts, depth)
        if key not in self.inline_values:
            self.inline_values[key] = self._inline_value(callee, env, facts, depth)
        return self.inline_values[key]

    def call(self, n, callee, args, env, facts, refs, depth, via):
        if callee.kind != KEYED:
            return self._call(n, callee, args, env, facts, refs, depth, via)
        key = (callee.key, tuple(args), facts, depth, via or callee.key, refs is not None)
        if key not in self.keyed_calls:
            found = [] if refs is not None else None
            value = self._call(n, callee, args, env, facts, found, depth, via)
            records = dict.fromkeys((r.callee, r.when, r.node, r.via) for r in found or ())
            self.keyed_calls[key] = value, records
        value, records = self.keyed_calls[key]
        if refs is not None:
            refs.extend(Ref(*record) for record in records)
        return value

    def _call(self, n, callee, args, env, facts, refs, depth, via):
        if callee.kind == CONST:
            if refs is not None:
                refs.append(Ref(callee.key, None, n, via))
            return sym(callee.cell.name) if callee.type in (I, B) else None
        if callee.kind == TIME:
            when = args[0] if args else None
            if refs is not None:
                if when is not None:
                    for guard in facts:
                        when = when.intersect_params(guard)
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

    def _inline_value(self, callee, env, facts, depth):
        rets = []
        self.block(callee.fdef.body, dict(env), facts, None, rets, depth + 1, None)
        if not rets: return None
        r = rets[0]
        for x in rets[1:]: r = join(r, x)
        return r
