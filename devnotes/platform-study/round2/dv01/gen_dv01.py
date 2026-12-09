"""Round 2: translate the live DV01 model (dv01_sec: Spaces Market, Actual, Valuation) mechanically to Julia.

Input is what dump_dv01.py and dump_formulas.py wrote from live modelx: the source of every Cell of each
Space as modelx holds it after build_model() (so the SEC formulas installed in Actual and Valuation, and the
ones each Space replaces, are already resolved per Space), the types and argument ranges a sample run saw,
the scalar References, the Data arrays and the ESG prices of path 1.

Output: one Julia file with
  - one mutable struct per Space (an *item*: its parameters, its References to other items, and one dense typed
    cache + filled-flags per Cell), a constructor and a reset!;
  - per Cell and Space, `B_name(p::Space, args...)` (the formula body, statement by statement) and
    `C_name(p::Space, args...)` (the memoised entry). The same Cell name in two Spaces is two methods of one
    Julia function: Julia's dispatch on the item type does what modelx does with one formula per Space.
  - a call on another item (`market().rate(a, b)`, `act.av_pp_open(m)`, `unshocked().base_price(m)`) is
    `C_rate(C_market(p), a, b)`: an ordinary typed call.
  - `Market(a, s, k)` (an item of another Space, by compound key) is `market_item(p.mk, a, s, k)`: a Dict keyed
    by a tuple, per World.
Nothing in a formula is rewritten by hand. What is hand-written is the header (about 40 lines: helpers and
the Market look-up) and the driver (run_dv01.jl), which stands for Outer and report.py.

Usage: python gen_dv01.py DUMP_DIR FORMULAS.json OUT.jl
"""
import ast
import json
import sys
import textwrap

DUMP, FJSON, OUTFILE = sys.argv[1:4]
F = json.load(open(FJSON)); PARAMS = F.pop("_params")
TY = json.load(open(DUMP + "/types.json")); RJ = json.load(open(DUMP + "/refs.json")); refs = RJ["refs"]
DATA = json.load(open(DUMP + "/data.json"))
JT = {"float": "Float64", "int": "Int", "bool": "Bool", "float64": "Float64", "int64": "Int", "bool_": "Bool"}
ITEMCELLS = {"market": "Market", "unshocked": "Market"}            # Cells whose value is an item of another Space
ITEMREFS = {"Valuation": {"act": "Actual"}}                           # References to an item of another Space
SPACES = ["Market", "Actual", "Valuation"]
BIN = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}
CMP = {ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">="}


def parse(src):
    return ast.parse(textwrap.dedent(src)).body[0]


fns = {sp: {n: parse(s) for n, s in F[sp].items() if s and s.lstrip().startswith("def")} for sp in SPACES}


def jtype(sp, name):
    if name in ITEMCELLS: return ITEMCELLS[name]
    ts = {JT.get(t) for t in TY["types"][sp].get(name, [])}
    if not ts: return "Any"                 # never evaluated by the sample
    if None in ts: return None              # a tuple, range, dict...: not a scalar Cell
    return "Float64" if "Float64" in ts else "Int" if "Int" in ts else "Bool"


cells = {sp: {n: jtype(sp, n) for n in fns[sp]} for sp in SPACES}
nonscalar = {sp: sorted(n for n, t in cells[sp].items() if t is None) for sp in SPACES}
cells = {sp: {n: t for n, t in c.items() if t} for sp, c in cells.items()}
allcells = set().union(*[set(c) for c in cells.values()])
unported = set()


class Tr:
    def __init__(self, sp, f):
        self.sp, self.f = sp, f
        self.args = [a.arg for a in f.args.args]
        self.locals = {t.id for n in ast.walk(f) for t in ([n.target] if isinstance(n, (ast.For, ast.AugAssign)) else n.targets if isinstance(n, ast.Assign) else [])
                       for t in ast.walk(t) if isinstance(t, ast.Name)} - set(self.args)

    def e(self, n):
        if isinstance(n, ast.Constant):
            v = n.value
            if v is True: return "true"
            if v is False: return "false"
            if isinstance(v, float): return repr(v) if v == v and abs(v) != float("inf") else ("NaN" if v != v else ("Inf" if v > 0 else "-Inf"))
            if isinstance(v, int): return str(v)
            if isinstance(v, str): return json.dumps(v)
            raise NotImplementedError(repr(v))
        if isinstance(n, ast.Name):
            if n.id in self.args or n.id in self.locals: return "v_" + n.id
            if n.id in PARAMS[self.sp]: return "p." + n.id
            if n.id in ITEMREFS.get(self.sp, {}): return "p." + n.id
            if n.id in refs: return "R_" + n.id
            raise NotImplementedError("name " + n.id)
        if isinstance(n, ast.BinOp):
            a, b = self.e(n.left), self.e(n.right)
            if type(n.op) in BIN: return f"({a} {BIN[type(n.op)]} {b})"
            if isinstance(n.op, ast.FloorDiv): return f"pyfloordiv({a}, {b})"
            if isinstance(n.op, ast.Mod): return f"mod({a}, {b})"
            if isinstance(n.op, ast.Pow): return f"pypow({a}, {b})"
            raise NotImplementedError(ast.dump(n.op))
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not): return f"!tb({self.e(n.operand)})"
            if isinstance(n.op, ast.USub): return f"(-{self.e(n.operand)})"
            raise NotImplementedError(ast.dump(n.op))
        if isinstance(n, ast.BoolOp):
            return "(" + (" && " if isinstance(n.op, ast.And) else " || ").join(f"tb({self.e(v)})" for v in n.values) + ")"
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.In, ast.NotIn)):
            c = n.comparators[0]
            if not isinstance(c, (ast.Tuple, ast.List, ast.Set)): raise NotImplementedError("in <non-literal>")
            test = "(" + self.e(n.left) + " in (" + "".join(self.e(x) + ", " for x in c.elts) + "))"
            return test if isinstance(n.ops[0], ast.In) else "!" + test
        if isinstance(n, ast.Compare):
            terms = [self.e(n.left)] + [self.e(c) for c in n.comparators]
            return "(" + " && ".join(f"({terms[i]} {CMP[type(op)]} {terms[i + 1]})" for i, op in enumerate(n.ops)) + ")"
        if isinstance(n, ast.IfExp):
            return f"(tb({self.e(n.test)}) ? {self.e(n.body)} : {self.e(n.orelse)})"
        if isinstance(n, ast.Subscript):
            idx = n.slice.elts if isinstance(n.slice, ast.Tuple) else [n.slice]
            return f"z({self.e(n.value)}, {', '.join(self.e(i) for i in idx)})"
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "data":
            return "D_" + n.attr
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id == "isinstance":
                t = ast.unparse(n.args[1]); x = self.e(n.args[0])
                return f"({x} isa Bool)" if t == "bool" else f"({x} isa Integer)" if "int" in t else f"({x} isa AbstractFloat)"
            a = [self.e(x) for x in n.args]
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "data":
                if DATA[f.attr]["kind"] == "skipped": raise NotImplementedError("data." + f.attr)
                return "D_" + f.attr
            if isinstance(f, ast.Attribute) and ast.unparse(f) == "ESG.P_t_T_path": return f"esg_P({', '.join(a)})"
            if isinstance(f, ast.Attribute) and ast.unparse(f) in ("math.floor", "math.ceil"): return f"py{f.attr}({a[0]})"
            if isinstance(f, ast.Attribute) and ast.unparse(f) == "float.__pow__": return f"pypow({a[0]}, {a[1]})"
            if isinstance(f, ast.Attribute) and f.attr in allcells:        # a Cell of another item: act.x(...), market().rate(...)
                return f"C_{f.attr}(" + ", ".join([self.e(f.value)] + a) + ")"
            if isinstance(f, ast.Name):
                if f.id == "Market": return "market_item(p.mk, " + ", ".join(a + ["-1"] * (3 - len(a))) + ")"
                if f.id in fns[self.sp] and f.id not in self.locals:
                    if f.id not in cells[self.sp]:
                        unported.add(f"{self.sp}.{f.id}")
                        return f'error("cell {f.id} is not ported")'
                    return f"C_{f.id}(" + ", ".join(["p"] + a) + ")"
                if f.id in ("max", "min"):
                    out = a[0]
                    for x in a[1:]: out = f"py{f.id}({out}, {x})"
                    return out
                if f.id == "float": return f"Float64({a[0]})"
                if f.id == "int": return f"pyint({a[0]})"
                if f.id == "bool": return f"tb({a[0]})"
                if f.id == "abs": return f"abs({a[0]})"
                if f.id == "len": return f"pylen({a[0]})"
                if f.id == "range": return f"(0:({a[0]} - 1))" if len(a) == 1 else f"({a[0]}:({a[1]} - 1))"
            raise NotImplementedError("call " + ast.unparse(f))
        raise NotImplementedError(type(n).__name__)

    def s(self, stmts, ind):
        out = []
        pad = "    " * ind
        for n in stmts:
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant): continue
            if isinstance(n, ast.Return): out.append(f"{pad}return {self.e(n.value)}")
            elif isinstance(n, ast.Assign):
                tgt = n.targets[0]
                lhs = "v_" + tgt.id if isinstance(tgt, ast.Name) else "(" + ", ".join("v_" + x.id for x in tgt.elts) + ")"
                out.append(f"{pad}{lhs} = {self.e(n.value)}")
            elif isinstance(n, ast.AugAssign): out.append(f"{pad}v_{n.target.id} = v_{n.target.id} {BIN[type(n.op)]} {self.e(n.value)}")
            elif isinstance(n, ast.If):
                out.append(f"{pad}if tb({self.e(n.test)})"); out += self.s(n.body, ind + 1)
                rest = n.orelse
                while len(rest) == 1 and isinstance(rest[0], ast.If):
                    out.append(f"{pad}elseif tb({self.e(rest[0].test)})"); out += self.s(rest[0].body, ind + 1); rest = rest[0].orelse
                if rest: out.append(f"{pad}else"); out += self.s(rest, ind + 1)
                out.append(f"{pad}end")
            elif isinstance(n, ast.For):
                out.append(f"{pad}for v_{n.target.id} in {self.e(n.iter)}"); out += self.s(n.body, ind + 1); out.append(f"{pad}end")
            elif isinstance(n, ast.Raise):
                if isinstance(n.exc, ast.Call) and isinstance(n.exc.func, ast.Name):
                    out.append(f'{pad}throw(PyRaised("{n.exc.func.id}", "{self.sp}.{self.f.name}"))')
                else:
                    out.append(f'{pad}{self.e(n.exc)}; throw(PyRaised("raise", "{self.sp}.{self.f.name}"))')
            elif isinstance(n, ast.Expr): out.append(f"{pad}{self.e(n.value)}")
            elif isinstance(n, ast.Pass): pass
            elif isinstance(n, ast.Continue): out.append(pad + "continue")
            elif isinstance(n, ast.Break): out.append(pad + "break")
            else: raise NotImplementedError(type(n).__name__)
        return out


def ranges(sp, name):
    r = TY["ranges"][sp].get(name)
    return list(zip(r["lo"], r["hi"])) if r else []


# one range per argument name and Space (every Cell taking `t` shares one size, as a modelx-cython spec does)
argrange = {sp: {} for sp in SPACES}
for sp in SPACES:
    for name in cells[sp]:
        for a, (lo, hi) in zip([x.arg for x in fns[sp][name].args.args], ranges(sp, name)):
            l0, h0 = argrange[sp].get(a, (lo, hi)); argrange[sp][a] = (min(l0, lo), max(h0, hi))

out = {sp: [] for sp in SPACES}; fields = {sp: [] for sp in SPACES}; ctor = {sp: [] for sp in SPACES}; reset = {sp: [] for sp in SPACES}
failed = {}; cellmaps = {sp: [] for sp in SPACES}; counts = {sp: dict(typed=0, untyped=0) for sp in SPACES}
for sp in SPACES:
    for name, ty in cells[sp].items():
        f = fns[sp][name]; tr = Tr(sp, f)
        try:
            body = tr.s(f.body, 1)
        except NotImplementedError as ex:
            failed[f"{sp}.{name}"] = str(ex); continue
        args = tr.args
        kinds = (TY["argkinds"][sp].get(name) or [])
        loc = f"    local {', '.join('v_' + x for x in sorted(tr.locals))}\n" if tr.locals else ""
        call = ", ".join(["p"] + ["v_" + a for a in args])
        if ty == "Any":
            counts[sp]["untyped"] += 1
            sig = ", ".join([f"p::{sp}"] + [f"v_{a}" for a in args])
            out[sp].append(f"function B_{name}({sig})\n{loc}" + "\n".join(body) + "\nend")
            key = "(" + "".join(f"v_{a}, " for a in args) + ")"
            fields[sp].append(f"    u_{name}::Dict{{Any,Any}}"); ctor[sp].append("Dict{Any,Any}()"); reset[sp].append(f"empty!(p.u_{name})")
            out[sp].append(f"function C_{name}({sig})\n    k = {key}\n    haskey(p.u_{name}, k) && return p.u_{name}[k]\n    v = B_{name}({call})\n    p.u_{name}[k] = v\n    return v\nend")
            continue
        counts[sp]["typed"] += 1
        isf = "float" in kinds or "other" in kinds
        sig = ", ".join([f"p::{sp}"] + [f"v_{a}" + ("" if isf else "::Int") for a in args])
        out[sp].append(f"function B_{name}({sig})\n{loc}" + "\n".join(body) + "\nend")
        if isf:
            out[sp].append(f"@inline C_{name}({sig})::{ty} = B_{name}({call})"); continue
        if not args:
            if ty == "Market":
                fields[sp] += [f"    c_{name}::Union{{Nothing,Market}}"]; ctor[sp] += ["nothing"]; reset[sp].append(f"p.c_{name} = nothing")
                out[sp].append(f"function C_{name}(p::{sp})::Market\n    c = p.c_{name}\n    c === nothing || return c\n    v::Market = B_{name}(p)\n    p.c_{name} = v\n    return v\nend")
            else:
                fields[sp] += [f"    c_{name}::{ty}", f"    h_{name}::Bool"]; ctor[sp] += [f"zero({ty})", "false"]; reset[sp].append(f"p.h_{name} = false")
                out[sp].append(f"function C_{name}(p::{sp})::{ty}\n    p.h_{name} && return p.c_{name}\n    v::{ty} = B_{name}(p)\n    p.c_{name} = v; p.h_{name} = true\n    return v\nend")
            cellmaps[sp].append(name); continue
        dims, offs = [], []
        for a, own in zip(args, ranges(sp, name)):
            lo, hi = argrange[sp][a] if a == "t" else own      # every Cell taking `t` shares one size; other arguments are sized per Cell
            lo, hi = min(lo, 0) - 2, hi + 2
            dims.append(hi - lo + 1); offs.append(1 - lo)
        nd = len(dims)
        ix = ", ".join(f"v_{a} + {o}" for a, o in zip(args, offs))
        fields[sp] += [f"    c_{name}::Array{{{ty},{nd}}}", f"    h_{name}::Array{{Bool,{nd}}}"]
        ctor[sp] += [f"Array{{{ty},{nd}}}(undef, {', '.join(map(str, dims))})" if ty == "Market" else f"zeros({ty}, {', '.join(map(str, dims))})", f"fill(false, {', '.join(map(str, dims))})"]
        reset[sp].append(f"fill!(p.h_{name}, false)")
        out[sp].append(f"function C_{name}({sig})::{ty}\n    p.h_{name}[{ix}] && return @inbounds p.c_{name}[{ix}]\n    v::{ty} = B_{name}({call})\n"
                       f"    @inbounds p.c_{name}[{ix}] = v; @inbounds p.h_{name}[{ix}] = true\n    return v\nend")
        cellmaps[sp].append(name)

hdr = ["# Generated by gen_dv01.py from the live DV01 model (dv01_sec). Do not edit.",
       "const DUMP = " + json.dumps(DUMP),
       "struct Z{T,N}; a::Array{T,N}; end                      # the model's arrays are indexed from 0",
       "@inline z(x::Z, i::Vararg{Integer}) = x.a[(i .+ 1)...]", "@inline pylen(x::Z) = length(x.a)",
       'load(name, ::Type{T}, dims...) where {T} = Z(collect(reshape(reinterpret(T, read(joinpath(DUMP, "data", name * ".bin"))), dims...)))',
       "@inline tb(x::Bool) = x", "@inline tb(x::Number) = x != 0",
       "@inline pymax(a, b) = ((x, y) = promote(a, b); ifelse(y > x, y, x))", "@inline pymin(a, b) = ((x, y) = promote(a, b); ifelse(y < x, y, x))",
       "@inline pyfloor(x) = floor(Int, x)", "@inline pyceil(x) = ceil(Int, x)",
       "@inline pyint(x::Integer) = Int(x)", "@inline pyint(x::AbstractFloat) = trunc(Int, x)",
       "@inline pyfloordiv(a::Integer, b::Integer) = fld(a, b)", "@inline pyfloordiv(a, b) = floor(a / b)",
       "struct PyRaised <: Exception; kind::String; cell::String; end",
       '@noinline pyoverflow() = throw(PyRaised("OverflowError", "pow"))',
       "@inline pypow(a::Integer, b::Integer) = b >= 0 ? a^b : Float64(a)^b",
       "@inline function pypow(a, b)     # the C library's pow, as Python uses; OverflowError as Python raises it",
       '    r = ccall((:pow, "libm.so.6"), Float64, (Float64, Float64), a, b)',
       "    (isinf(r) && isfinite(a) && isfinite(b) && a != 0) && pyoverflow()", "    return r", "end"]
for k, v in refs.items():
    if v["kind"] == "inttuple": continue
    val = {"str": lambda: str(v["value"]), "bool": lambda: "true" if v["value"] else "false", "int": lambda: str(v["value"]),
           "float": lambda: repr(float.fromhex(v["value"]))}[v["kind"]]()
    hdr.append(f"const R_{k} = {val}")
for k, v in DATA.items():
    if v["kind"] == "scalar": hdr.append(f"const D_{k} = {v['value']}")
    elif v["kind"] == "array":
        jt = {"float64": "Float64", "int64": "Int64", "uint8": "Bool"}[v["dtype"]]
        hdr.append(f'const D_{k} = load("{k}", {jt}, {", ".join(map(str, v["shape"]))})')
hdr += ['const ESG_P = let a = reinterpret(Float64, read(joinpath(DUMP, "esg_P.bin"))); n = 41; collect(reshape(a, n, length(a) ÷ n)); end',
        '@inline esg_P(i::Int, j::Int, s::Int) = (s == 1 || error("only ESG path 1 was exported"); @inbounds ESG_P[i + 1, j + 1])']
hdr.append("const MarketBook = Dict{NTuple{3,Int},Any}      # Market items by (as_of_month, scen_id, shock); the value type is Market (declared below)")
for sp in SPACES:
    extra = [f"    {a}::Int" for a in PARAMS[sp]] + [f"    {r}::{t}" for r, t in ITEMREFS.get(sp, {}).items()]
    mk = "    mk::MarketBook"
    hdr.append(f"mutable struct {sp}\n{mk}\n" + "\n".join(extra + fields[sp]) + f"\n    {sp}(mk) = (p = new(mk); init!(p); p)\nend")
    inits = [ln.strip().split("::")[0] for ln in fields[sp]]
    hdr.append(f"function init!(p::{sp})\n" + "\n".join(f"    p.{n} = {c}" for n, c in zip(inits, ctor[sp])) + "\n    return p\nend")
    hdr.append(f"function reset!(p::{sp})\n    " + "\n    ".join(reset[sp]) + "\n    return p\nend")
hdr.append("""# an item of Market by its compound key: a Dict keyed by a tuple (per World, so per thread)
function market_item(mk, a::Int, s::Int, k::Int)::Market
    m = get(mk, (a, s, k), nothing)
    m === nothing || return m::Market
    v = Market(mk); v.as_of_month = a; v.scen_id = s; v.shock = k
    mk[(a, s, k)] = v
    return v
end""")
body = "\n\n".join("\n\n".join(out[sp]) for sp in SPACES)
tail = "\n".join(f"const CELLS_{sp} = Dict{{String,Function}}(" + ", ".join(f'"{n}" => C_{n}' for n in cellmaps[sp]) + ")" for sp in SPACES)
src = "\n".join(hdr) + "\n\n" + body + "\n\n" + tail + "\n"
open(OUTFILE, "w").write(src)
for sp in SPACES:
    print(f"{sp}: {len(F[sp])} Cells; translated {counts[sp]['typed']} typed + {counts[sp]['untyped']} never evaluated by the sample (untyped); non-scalar, left out: {nonscalar[sp]}")
print(f"failed: {failed}")
print(f"called but not ported: {sorted(unported)}")
print(f"generated {len(src.splitlines())} Julia lines; hand-written header about 45 lines")
