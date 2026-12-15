# Generator: schedule/<model>.json -> Julia source text of one model in one precision (BACKEND-SPEC).
#   gen_model(schedule_path, prec) -> (source::String, meta::Dict)
# The source defines a module with one @inline function per constant, month cell, pure and keyed function,
# the per-policy `constants` and the per-month `month` step. The same functions are the CPU loop form, the
# CUDA.jl kernel's per-thread code and the kernel's CPU emulation. No Python formula is read: only the
# schedule's nodes. Precision: f64 | f32 | mixed (spec 2a; in mixed each floating node's "p" decides).
module Gen

using JSON

const KW = Set(["end", "function", "begin", "local", "global", "do", "type", "module", "if", "else", "elseif",
                "for", "while", "let", "try", "catch", "finally", "return", "break", "continue", "macro", "quote",
                "struct", "mutable", "abstract", "primitive", "import", "using", "export", "const", "true", "false"])
jid(s) = replace(String(s), r"[^A-Za-z0-9_]" => "_")

mutable struct G
    S::Dict{String,Any}
    prec::String
    double::Set{String}
    fields::Dict{String,Any}
    store::Dict{String,Symbol}        # data field -> :df | :dd | :di
    addr::Dict{String,Any}            # data field -> (shared::Bool, offset)
    fix::Dict{Symbol,Int}             # size of the shared region per store
    rings::Dict{String,Any}           # cell -> (store, base slot, depth, size, type)
    cache::Dict{String,Any}           # cached pure function -> (month slot, value store, value slot)
    nslots::Dict{Symbol,Int}
    celltype::Dict{String,String}     # month cell -> Julia type
    consts::Vector{Any}
    io::IOBuffer
    itemp::Dict{String,Int}          # item parameter -> ri slot (nested level)
    imps::Dict{String,Any}           # import field -> (store, slot) (nested level)
    T0::String                       # the month loop's first month: "0" or the start constant
end

# ---- precision -------------------------------------------------------------------------------------------
"64, 32 or nothing for a node or body of schedule type `ty` with mixed precision tag `p`."
function fpof(g::G, ty, p)
    ty == "f64" || return nothing
    g.prec == "f64" && return 64
    g.prec == "f32" && return 32
    return p == "d" ? 64 : 32
end
fp(g::G, n) = fpof(g, n["type"], get(n, "p", "r"))
ftype(b) = b == 64 ? "Float64" : "Float32"
function jtype(g::G, ty, p)
    ty == "i64" && return "Int64"
    ty == "bool" && return "Bool"
    return ftype(fpof(g, ty, p))
end
zero_of(jt) = jt == "Int64" ? "0" : jt == "Bool" ? "false" : jt == "Float64" ? "0.0" : "0.0f0"
tup(xs) = isempty(xs) ? "()" : "(" * join(xs, ", ") * ",)"
conv(code, have, want) = (have === nothing || want === nothing || have == want) ? code : "$(ftype(want))($code)"

function flit(v, b)
    if v isa String
        x = Dict("nan" => NaN, "inf" => Inf, "-inf" => -Inf)[v]
    else
        x = Float64(v)
    end
    if b == 64
        isnan(x) && return "NaN"
        isinf(x) && return x > 0 ? "Inf" : "(-Inf)"
        return "($(repr(x)))"
    else
        y = Float32(x)
        isnan(y) && return "NaN32"
        isinf(y) && return y > 0 ? "Inf32" : "(-Inf32)"
        return "($(repr(y)))"
    end
end

# ---- precision annotation (port of backends/reference/precision.py) ----------------------------------------
const ARITH = ("add", "sub", "mul", "div", "div_checked", "floordiv", "mod", "pow", "min", "max", "neg", "abs", "round_n",
               "expm1", "log1p")
const CMP = ("eq", "ne", "lt", "le", "gt", "ge")
const ORD = Dict{Any,Int}(nothing => 0, "x" => 1, "r" => 2, "d" => 3)
pjoin(a, b) = ORD[a] >= ORD[b] ? a : b

"Write \"p\" on every floating node for the double set `dbl` (BACKEND-SPEC section 2a)."
function annotate!(S, dbl)
    var = Dict{String,String}()
    for sec in ("constants", "pure_functions", "keyed_functions"), b in S[sec]
        var[b["name"]] = b["name"] in dbl ? "d" : "r"
    end
    for b in S["month"]["cells"]
        var[b["name"]] = b["name"] in dbl ? "d" : "r"
    end
    dvar = Dict(f["name"] => (f["name"] in dbl ? "d" : "r") for f in S["inputs"]["fields"])
    function pr(n, bp)
        op = n["op"]
        n["type"] != "f64" && return nothing
        op == "const" && return "x"
        op == "local" && return bp
        op == "cast" && return "x"
        op in ("data_scalar", "data_policy", "data_table") && return dvar[n["name"]]
        op in ("const_ref", "cur", "hist", "call_pure", "call_keyed") && return var[n["name"]]
        op == "select" && return pjoin(pr(n["a"], bp), pr(n["b"], bp))
        if op in ARITH
            p = nothing
            for k in ("a", "b", "x")
                haskey(n, k) && n[k]["type"] == "f64" && (p = pjoin(p, pr(n[k], bp)))
            end
            return something(p, "x")
        end
        error("floating node $op")
    end
    function resolve(n, ctx, bp)
        op = n["op"]
        here = nothing
        if n["type"] == "f64"
            p = pr(n, bp)
            p = p == "x" ? ctx : p
            n["p"] = something(p, "r")
            here = n["p"]
        end
        if op in CMP
            j = pjoin(pr(n["a"], bp), pr(n["b"], bp))
            j = j in ("x", nothing) ? "r" : j
            resolve(n["a"], j, bp); resolve(n["b"], j, bp)
            return
        end
        if op == "cast" && n["type"] != "f64" && n["x"]["type"] == "f64"
            resolve(n["x"], "r", bp); return
        end
        for (k, v) in n
            k in ("op", "type", "p", "name", "value", "per_policy", "shift", "cached") && continue
            if v isa AbstractDict && haskey(v, "op")
                resolve(v, (here !== nothing && v["type"] == "f64") ? here : "r", bp)
            elseif v isa AbstractVector
                for x in v
                    x isa AbstractDict && haskey(x, "op") && resolve(x, (here !== nothing && x["type"] == "f64") ? here : "r", bp)
                end
            end
        end
    end
    function stmts(L, bp)
        for s in L
            k = s["s"]
            if k in ("let", "return")
                resolve(s["x"], bp, bp)
            elseif k == "set_param"
                resolve(s["x"], "r", bp)
            elseif k == "if"
                resolve(s["c"], "r", bp); stmts(s["then"], bp); stmts(s["else"], bp)
            end
        end
    end
    for sec in ("constants", "pure_functions", "keyed_functions"), b in S[sec]
        b["p"] = var[b["name"]]; stmts(b["stmts"], b["p"])
    end
    for b in S["month"]["cells"]
        b["p"] = var[b["name"]]; stmts(b["stmts"], b["p"])
    end
    return dbl
end

# ---- layout ------------------------------------------------------------------------------------------------
function layout!(g::G)
    off = Dict(:df => 0, :dd => 0, :di => 0)
    prow = Dict(:df => 0, :dd => 0, :di => 0)
    for f in g.S["inputs"]["fields"]
        nm = f["name"]
        st = f["dtype"] == "i64" ? :di : (g.prec == "f64" || (g.prec == "mixed" && nm in g.double)) ? :dd : :df
        g.store[nm] = st
        f["role"] in ("scalar", "item_param", "import") && continue
        shape = Int.(f["shape"])
        if f["role"] == "policy" || get(f, "per_policy", false) == true
            inner = prod(shape[2:end]; init = 1)
            g.addr[nm] = (false, prow[st], inner)       # per-row: base (in rows), elements per row
            prow[st] += inner
        else
            g.addr[nm] = (true, off[st], prod(shape))
            off[st] += prod(shape)
        end
    end
    g.fix = off
    return prow
end

function scratch!(g::G)
    ns = Dict(:rf => 0, :rd => 0, :ri => 2)     # ri slots 0, 1: error flags, first raising cell
    for c in g.S["month"]["cells"]
        haskey(c, "ring_size") || continue
        b = fpof(g, c["type"], get(c, "p", "r"))
        st = b === nothing ? :ri : b == 64 ? :rd : :rf
        g.rings[c["name"]] = (st, ns[st], Int(c["ring_depth"]), Int(c["ring_size"]), c["type"])
        ns[st] += Int(c["ring_size"])
    end
    for f in g.S["pure_functions"]
        f["month_cached"] || continue
        length(f["params"]) == 1 || error("cached pure function $(f["name"]) has extra parameters")
        b = fpof(g, f["type"], get(f, "p", "r"))
        st = b === nothing ? :ri : b == 64 ? :rd : :rf
        g.cache[f["name"]] = (ns[:ri], st, ns[st] + (st == :ri ? 1 : 0))
        if st == :ri
            ns[:ri] += 2
        else
            ns[:ri] += 1; ns[st] += 1
        end
    end
    for f in g.S["inputs"]["fields"]                # a nested level's item parameters and imports
        if f["role"] == "item_param"
            g.itemp[f["name"]] = ns[:ri]; ns[:ri] += 1
        elseif f["role"] == "import"
            st = g.store[f["name"]] == :dd ? :rd : g.store[f["name"]] == :df ? :rf : :ri
            g.imps[f["name"]] = (st, ns[st]); ns[st] += 1
        end
    end
    g.nslots = ns
end

# ---- expressions -------------------------------------------------------------------------------------------
struct B                               # body context
    fp::Union{Nothing,Int}
    kind::Symbol                       # :const | :month | :pure | :keyed
    lfp::Dict{String,Any}              # floating local -> its precision
end
B(fp, kind) = B(fp, kind, Dict{String,Any}())

"(code, precision) of node n."
function ex(g::G, n, b::B)
    op, ty = n["op"], n["type"]
    P = fp(g, n)
    E(k) = ex(g, n[k], b)[1]
    F(k) = (x = ex(g, n[k], b); conv(x[1], x[2], P))
    if op == "native"
        code = n["julia"]
        for (i, arg) in enumerate(n["args"])
            code = replace(code, "{$(i-1)}" => ex(g, arg, b)[1])
        end
        return code, nothing
    end
    if op == "const"
        v = n["value"]
        ty == "f64" && return flit(v, P), P
        ty == "i64" && return "Int64($(Int(v)))", nothing
        return (v ? "true" : "false"), nothing
    elseif op == "local"
        return "l_" * jid(n["name"]), P
    elseif op == "param"
        return "a_" * jid(n["name"]), nothing
    elseif op == "month"
        return "t", nothing
    elseif op == "cast"
        frm = n["x"]["type"]
        x = E("x")
        ty == "f64" && return "$(ftype(P))($x)", P
        ty == "i64" && return (frm == "f64" ? "f2i($x)" : "Int64($x)"), nothing
        error("cast to bool")
    elseif op in ("add", "sub", "mul")
        o = Dict("add" => "+", "sub" => "-", "mul" => "*")[op]
        return (P === nothing ? "($(E("a")) $o $(E("b")))" : "($(F("a")) $o $(F("b")))"), P
    elseif op == "div"
        return "($(F("a")) / $(F("b")))", P
    elseif op == "div_checked"
        return "fdiv_checked(ctx, $(F("a")), $(F("b")))", P
    elseif op == "floordiv"
        return (P === nothing ? "ifloordiv(ctx, $(E("a")), $(E("b")))" : "ffloordiv(ctx, $(F("a")), $(F("b")))"), P
    elseif op == "mod"
        return (P === nothing ? "imod_py(ctx, $(E("a")), $(E("b")))" : "fmod_py(ctx, $(F("a")), $(F("b")))"), P
    elseif op == "pow"
        return (P === nothing ? "ipow(ctx, $(E("a")), $(E("b")))" : "pypow(ctx, $(F("a")), $(F("b")))"), P
    elseif op == "neg"
        return "(-$(P === nothing ? E("x") : F("x")))", P
    elseif op == "not"
        return "(!$(E("x")))", nothing
    elseif op in ("and", "or")
        o = op == "and" ? " && " : " || "
        return "(" * join([ex(g, a, b)[1] for a in n["args"]], o) * ")", nothing
    elseif op in ("eq", "ne", "lt", "le", "gt", "ge")
        a, pa = ex(g, n["a"], b); c, pb = ex(g, n["b"], b)
        w = (pa !== nothing && pb !== nothing) ? max(pa, pb) : nothing
        o = Dict("eq" => "==", "ne" => "!=", "lt" => "<", "le" => "<=", "gt" => ">", "ge" => ">=")[op]
        return "($(conv(a, pa, w)) $o $(conv(c, pb, w)))", nothing
    elseif op == "select"
        c = E("c")
        a, bb = P === nothing ? (E("a"), E("b")) : (F("a"), F("b"))
        return "($c ? $a : $bb)", P
    elseif op in ("max", "min")
        a, bb = P === nothing ? (E("a"), E("b")) : (F("a"), F("b"))
        return "py$op($a, $bb)", P
    elseif op == "abs"
        return "abs($(P === nothing ? E("x") : F("x")))", P
    elseif op in ("expm1", "log1p")
        # native, stable: exp(x) - 1 and log(1 + x) without cancellation near 0 (CPU: Julia's Base.Math; GPU:
        # libdevice __nv_expm1(f) / __nv_log1p(f) through CUDA.jl); log1p below -1 gives NaN (no exception)
        return op == "log1p" ? "pylog1p(ctx, $(F("x")))" : "pyexpm1($(F("x")))", P
    elseif op == "round_n"
        # in the build's own precision (default), or in binary64 with PILOT_ROUND_F64=1 (the earlier rule)
        x, px = ex(g, n["x"], b)
        get(ENV, "PILOT_ROUND_F64", "0") == "1" && return conv("round_n(ctx, $(conv(x, px, 64)), $(E("n")))", 64, P), P
        return "round_n(ctx, $(conv(x, px, P)), $(E("n")))", P
    elseif op == "round_i"
        x, px = ex(g, n["x"], b)
        get(ENV, "PILOT_ROUND_F64", "0") == "1" && return "round_i(ctx, $(conv(x, px, 64)))", nothing
        return "round_i(ctx, $x)", nothing
    elseif op == "data_scalar" && haskey(g.itemp, n["name"])
        return "(@inbounds ctx.ri[slot(ctx, $(g.itemp[n["name"]]))])", nothing
    elseif op == "data_policy" && haskey(g.imps, n["name"])
        st, sl = g.imps[n["name"]]
        return "(@inbounds ctx.$st[slot(ctx, $sl)])", P
    elseif op == "data_scalar"
        f = g.fields[n["name"]]
        v = f["value"]
        f["dtype"] == "i64" && return "Int64($(Int(v isa Bool ? Int(v) : v)))", nothing
        return flit(v isa Bool ? Int(v) : v, P), P
    elseif op == "data_policy"
        return dataref(g, n["name"], "0"), P
    elseif op == "data_table"
        nm = n["name"]
        shape = Int.(g.fields[nm]["shape"])
        dims = n["per_policy"] ? shape[2:end] : shape
        idx = [ex(g, i, b)[1] for i in n["idx"]]
        terms = String[]
        stride = 1
        for (d, i) in enumerate(idx)
            push!(terms, stride == 1 ? "ix(ctx, $i, $(dims[d]))" : "$stride * ix(ctx, $i, $(dims[d]))")
            stride *= dims[d]
        end
        o = isempty(terms) ? "0" : join(terms, " + ")
        return "(let o = $o; $(dataref(g, nm, "o")) end)", P
    elseif op == "const_ref"
        return "k.c_" * jid(n["name"]), P
    elseif op == "cur"
        return "u_" * jid(n["name"]), P
    elseif op == "hist"
        g.T0 == "0" && return "h_$(jid(n["name"]))(ctx, t + $(Int(n["shift"])), $(E("t")))", P
        return "h_$(jid(n["name"]))(ctx, t + $(Int(n["shift"])) - $(g.T0), $(E("t")) - $(g.T0))", P
    elseif op == "call_pure"
        nm = n["name"]
        args = [ex(g, a, b)[1] for a in n["args"]]
        if n["cached"]
            return "pc_$(jid(nm))(ctx, k, $(E("t")))", P
        end
        return "p_$(jid(nm))(" * join(["ctx", "k", E("t"), args...], ", ") * ")", P
    elseif op == "call_keyed"
        args = [ex(g, a, b)[1] for a in n["args"]]
        return "q_$(jid(n["name"]))(" * join(["ctx", "k", "t", args...], ", ") * ")", P
    end
    error("node $op")
end

"A data element: offset `o` (0-based, within the field's dimensions after the row for per-row fields)."
function dataref(g::G, nm, o)
    st = g.store[nm]
    shared, base, _ = g.addr[nm]
    if shared
        return "(@inbounds ctx.$st[$(base + 1) + $o])"
    end
    fixn = g.fix[st]
    return "(@inbounds ctx.$st[$(fixn) + ctx.nrows * ($base + $o) + ctx.row])"
end

# ---- statements --------------------------------------------------------------------------------------------
function stmts(g::G, io, L, b::B, ind, rtype)
    for s in L
        k = s["s"]
        if k == "native_assign"
            println(io, ind, "l_", jid(s["name"]), " = ", ex(g, s["x"], b)[1])
        elseif k == "let"
            x, px = ex(g, s["x"], b)
            println(io, ind, "l_", jid(s["name"]), " = ", conv(x, px, get(b.lfp, s["name"], nothing)))
        elseif k == "set_param"
            println(io, ind, "a_", jid(s["name"]), " = ", ex(g, s["x"], b)[1])
        elseif k == "if"
            println(io, ind, "if ", ex(g, s["c"], b)[1])
            stmts(g, io, s["then"], b, ind * "    ", rtype)
            println(io, ind, "else")
            stmts(g, io, s["else"], b, ind * "    ", rtype)
            println(io, ind, "end")
        elseif k == "return"
            x, px = ex(g, s["x"], b)
            println(io, ind, "return ", conv(x, px, b.fp), "::", rtype)
        elseif k == "raise"
            println(io, ind, "raise!(ctx, ", Int(s["cell_id"]), "); return ", zero_of(rtype))
        else
            error("statement $k")
        end
    end
end

function body(g::G, io, f, b::B, header, rtype)
    # PILOT_GEN_INLINE=all (force every body inline into the month step) | auto (Julia's inliner decides)
    println(io, get(ENV, "PILOT_GEN_INLINE", "all") == "all" ? "@inline function " : "function ", header, "::", rtype)
    # a floating local has its body's precision; in a non-floating body (the reference keeps the assigned
    # value's precision) the precision of the expressions assigned to it
    lets = Dict{String,Any}()
    scan(L) = for s in L
        s["s"] == "let" && !haskey(lets, s["name"]) && (lets[s["name"]] = ex(g, s["x"], b)[2])
        s["s"] == "if" && (scan(s["then"]); scan(s["else"]))
    end
    scan(f["stmts"])
    for l in f["locals"]
        l["type"] == "f64" || continue
        b.lfp[l["name"]] = b.fp !== nothing ? b.fp : something(get(lets, l["name"], nothing), g.prec == "f32" ? 32 : 64)
    end
    for l in f["locals"]
        jt = l["type"] == "f64" ? ftype(b.lfp[l["name"]]) : jtype(g, l["type"], "r")
        println(io, "    local l_", jid(l["name"]), "::", jt, " = ", zero_of(jt))
    end
    b.kind == :const && println(io, "    t = 0")
    stmts(g, io, f["stmts"], b, "    ", rtype)
    println(io, "    return ", zero_of(rtype))      # unreachable: every path returns or raises
    println(io, "end")
end

"Names of the month cells a body reads with `cur`, in first-use order."
function curs(n, acc = String[])
    if n isa AbstractDict
        get(n, "op", "") == "cur" && !(n["name"] in acc) && push!(acc, n["name"])
        for v in values(n)
            curs(v, acc)
        end
    elseif n isa AbstractVector
        for v in n
            curs(v, acc)
        end
    end
    return acc
end

# ---- the module --------------------------------------------------------------------------------------------
"""Source of one model: `double` = the declared double set (default: the schedule's precision.double)."""
function gen_model(path::AbstractString, prec::AbstractString; double = nothing)
    S = JSON.parsefile(path; dicttype = Dict{String,Any})
    dbl = double === nothing ? Set{String}(get(get(S, "precision", Dict()), "double", String[])) : Set{String}(double)
    src, meta = gen_module(S, prec, dbl, "GM", path)
    if haskey(S, "levels")                     # a nested model (DV01): the valuation level's module too
        lv = S["levels"][0+1]
        vsrc, vmeta = gen_module(lv["schedule"], prec, dbl, "GV", path)
        src *= "\n" * vsrc
        meta["level"] = Dict("name" => lv["name"], "items" => lv["items"], "imports" => lv["imports"],
                             "params" => lv["params"], "T" => vmeta["T"])
        meta["report"] = S["report"]
    end
    meta["double"] = sort(collect(dbl))
    return src, meta
end

function gen_module(S, prec, dbl, modname, path)
    prec == "mixed" && annotate!(S, dbl)
    st0 = get(S["month"], "start", nothing)
    g = G(S, prec, dbl, Dict(f["name"] => f for f in S["inputs"]["fields"]), Dict(), Dict(), Dict(), Dict(),
          Dict(), Dict(), Dict(), [], IOBuffer(), Dict(), Dict(), st0 === nothing ? "0" : "k.c_" * jid(st0["constant"]))
    prow = layout!(g)
    scratch!(g)
    io = g.io
    T = Int(S["inputs"]["T"]); P = Int(S["inputs"]["points"])
    Qs = S["quantities"]; cells = S["month"]["cells"]
    disc = [c for c in cells if c["type"] in ("i64", "bool")]
    jt(x) = jtype(g, x["type"], get(x, "p", "r"))
    for c in cells
        g.celltype[c["name"]] = jt(c)
    end
    println(io, "# Generated by backends/julia/src/gen.jl from schedule/$(basename(path)), precision $prec. Do not edit.")
    println(io, "module $modname\nusing ..RT\n")
    println(io, "const MODEL = \"$(S["model"])\"; const PREC = \"$prec\"")
    println(io, "const T = $T; const P = $P; const Q = $(length(Qs)); const DMAX = $(Int(S["month"]["max_delay"])); const NDISC = $(length(disc))")
    println(io, "const QDELAY = ", tup([string(Int(q["delay"])) for q in Qs]))
    println(io, "const QT = ", (prec == "f32" && get(ENV, "PILOT_F32_REDUCE", "1") == "1") ? "Float32" : "Float64")
    println(io, "const QNAMES = ", tup(["\"$(q["name"])\"" for q in Qs]))
    println(io, "const DDELAY = ", tup([string(Int(c["delay"])) for c in disc]))
    println(io, "const NSLOT_F = $(g.nslots[:rf]); const NSLOT_D = $(g.nslots[:rd]); const NSLOT_I = $(g.nslots[:ri])")
    println(io, "const FIX = (df = $(g.fix[:df]), dd = $(g.fix[:dd]), di = $(g.fix[:di]))")
    println(io, "const PERROW = (df = $(prow[:df]), dd = $(prow[:dd]), di = $(prow[:di]))")
    # data layout for the host: (name, store, shared, base, elements)
    println(io, "const LAYOUT = (")
    for f in S["inputs"]["fields"]
        f["role"] in ("scalar", "item_param", "import") && continue
        sh, base, n = g.addr[f["name"]]
        println(io, "    (\"$(f["name"])\", :$(g.store[f["name"]]), $sh, $base, $n),")
    end
    println(io, ")\n")
    # a nested level's item parameters and imports: set by the driver in the thread's scratch
    println(io, "const ITEM_PARAMS = ", tup(["\"$k\"" for k in keys(g.itemp)]))
    println(io, "@inline function set_param!(ctx, name::Symbol, v::Int64)")
    for (k, sl) in g.itemp
        println(io, "    name === :$(jid(k)) && (@inbounds ctx.ri[slot(ctx, $sl)] = v)")
    end
    println(io, "    return nothing\nend")
    println(io, "@inline function set_import!(ctx, name::Symbol, v::Float64)")
    for (k, (st, sl)) in g.imps
        T = st == :rd ? "Float64" : st == :rf ? "Float32" : "Int64"
        println(io, "    name === :$(jid(k)) && (@inbounds ctx.$st[slot(ctx, $sl)] = $T(v))")
    end
    println(io, "    return nothing\nend")
    # by index (kernels cannot take Symbols): IMPORT_NAMES / PARAM_NAMES give the order
    imps = collect(g.imps); pars = collect(g.itemp)
    println(io, "const IMPORT_NAMES = ", tup(["\"$(k)\"" for (k, _) in imps]))
    println(io, "const PARAM_NAMES = ", tup(["\"$(k)\"" for (k, _) in pars]))
    println(io, "@inline function set_import_ix!(ctx, j::Int, v::Float64)")
    for (x, (k, (st, sl))) in enumerate(imps)
        T = st == :rd ? "Float64" : st == :rf ? "Float32" : "Int64"
        println(io, "    j == $x && (@inbounds ctx.$st[slot(ctx, $sl)] = $T(v))")
    end
    println(io, "    return nothing\nend")
    println(io, "@inline function set_param_ix!(ctx, j::Int, v::Int64)")
    for (x, (k, sl)) in enumerate(pars)
        println(io, "    j == $x && (@inbounds ctx.ri[slot(ctx, $sl)] = v)")
    end
    println(io, "    return nothing\nend")
    println(io, "@inline start(k) = $(replace(g.T0, "k." => "k."))\n")
    # constants record
    println(io, "struct K")
    for c in S["constants"]
        println(io, "    c_", jid(c["name"]), "::", jt(c))
    end
    println(io, "end")
    println(io, "@inline k0() = K(", join([zero_of(jt(c)) for c in S["constants"]], ", "), ")\n")
    # rings
    for (nm, (st, base, D, size, ty)) in g.rings
        rd = ty == "bool" ? "(@inbounds ctx.ri[slot(ctx, i)] != 0)" : "(@inbounds ctx.$st[slot(ctx, i)])"
        println(io, "@inline function h_$(jid(nm))(ctx, lat::Int64, m::Int64)")
        println(io, "    if m < 0 || m > lat || lat - m > $D")
        println(io, "        seterr!(ctx, ERR_HIST); i = $base; return $rd")
        println(io, "    end")
        println(io, "    i = $base + (m & $(size - 1)); return $rd")
        println(io, "end")
        val = ty == "bool" ? "Int64(v)" : "v"
        println(io, "@inline wr_$(jid(nm))(ctx, t::Int64, v) = (@inbounds ctx.$st[slot(ctx, $base + (t & $(size - 1)))] = $val; nothing)")
    end
    println(io)
    # constants
    for c in S["constants"]
        body(g, io, c, B(fpof(g, c["type"], get(c, "p", "r")), :const), "c_$(jid(c["name"]))(ctx, k::K)", jt(c))
    end
    # pure functions
    for f in S["pure_functions"]
        ps = ["a_$(jid(p))::Int64" for p in f["params"][2:end]]
        body(g, io, f, B(fpof(g, f["type"], get(f, "p", "r")), :pure),
             "p_$(jid(f["name"]))(" * join(["ctx", "k::K", "t::Int64", ps...], ", ") * ")", jt(f))
        if haskey(g.cache, f["name"])
            ms, st, vs = g.cache[f["name"]]
            r = jt(f)
            rd = r == "Bool" ? "(@inbounds ctx.ri[slot(ctx, $vs)] != 0)" : "(@inbounds ctx.$st[slot(ctx, $vs)])"
            wv = r == "Bool" ? "Int64(v)" : "v"
            println(io, "@inline function pc_$(jid(f["name"]))(ctx, k::K, t::Int64)::$r")
            println(io, "    @inbounds ctx.ri[slot(ctx, $ms)] == t && return $rd")
            println(io, "    v = p_$(jid(f["name"]))(ctx, k, t)")
            println(io, "    @inbounds ctx.ri[slot(ctx, $ms)] = t; @inbounds ctx.$st[slot(ctx, $vs)] = $wv")
            println(io, "    return v\nend")
        end
    end
    # keyed functions
    for f in S["keyed_functions"]
        ps = ["a_$(jid(p))::Int64" for p in f["params"]]
        body(g, io, f, B(fpof(g, f["type"], get(f, "p", "r")), :keyed),
             "q_$(jid(f["name"]))(" * join(["ctx", "k::K", "t::Int64", ps...], ", ") * ")", jt(f))
    end
    # month cells
    cargs = Dict{String,Vector{String}}()
    for c in cells
        us = curs(c["stmts"])
        cargs[c["name"]] = us
        hdr = "m_$(jid(c["name"]))(" * join(["ctx", "k::K", "t::Int64", ["u_$(jid(u))::$(g.celltype[u])" for u in us]...], ", ") * ")"
        body(g, io, c, B(fpof(g, c["type"], get(c, "p", "r")), :month), hdr, jt(c))
    end
    # per-policy constants and horizon
    println(io, "\n\"The policy's constants (in order) and its horizon L; resets its error flags and caches.\"")
    println(io, "@inline function constants(ctx)")
    println(io, "    @inbounds ctx.ri[slot(ctx, 0)] = 0; @inbounds ctx.ri[slot(ctx, 1)] = 0")
    for (nm, (ms, _, _)) in g.cache
        println(io, "    @inbounds ctx.ri[slot(ctx, $ms)] = typemin(Int64)")
    end
    println(io, "    k = k0()")
    cn = [jid(c["name"]) for c in S["constants"]]
    for (i, c) in enumerate(cn)
        flds = [j == i ? "v" : "k.c_$(cn[j])" for j in eachindex(cn)]
        println(io, "    v = c_$c(ctx, k); k = K(", join(flds, ", "), ")")
    end
    hz = jid(S["horizon"]["constant"])
    hconv = S["horizon"]["type"] == "f64" ? "f2i(Float64(k.c_$hz))" : "Int64(k.c_$hz)"
    println(io, "    L = (@inbounds ctx.ri[slot(ctx, 0)]) != 0 ? 0 : $hconv")
    println(io, "    if L > T\n        seterr!(ctx, ERR_HORIZON); L = T\n    end")
    println(io, "    return k, L\nend\n")
    # month step
    println(io, "\"Month t0 of the loop: every month cell once, in order (delayed cells at t0 - delay); returns the")
    println(io, "quantities' values (Float64, 0.0 outside [0, L)) and the discrete cells' values.\"")
    println(io, "@inline function month(ctx, k::K, t0::Int64, L::Int64)")
    for c in cells
        nm = jid(c["name"]); d = Int(c["delay"]); ty = g.celltype[c["name"]]
        args = join(["ctx", "k", "tc", ["u_$(jid(u))" for u in cargs[c["name"]]]...], ", ")
        wr = haskey(g.rings, c["name"]) ? (g.T0 == "0" ? "; wr_$nm(ctx, tc, v)" : "; wr_$nm(ctx, tc - $(g.T0), v)") : ""
        println(io, "    tc = t0 - $d")
        println(io, "    u_$nm = if $(g.T0) <= tc < L\n        v = m_$nm($args)$wr; v\n    else\n        $(zero_of(ty))\n    end")
    end
    # quantity values in QT: binary32 in the f32 build (PILOT_F32_REDUCE=1, default: no float64 work in the month
    # step; integer quantities are exact up to 2^24), else binary64. Callers widen to Float64 where they store.
    QT = (prec == "f32" && get(ENV, "PILOT_F32_REDUCE", "1") == "1") ? "Float32" : "Float64"
    qv = ["ifelse($(g.T0) <= t0 - $(Int(q["delay"])) < L, $QT(u_$(jid(q["cell"]))), zero($QT))" for q in Qs]
    dv = ["Int64(u_$(jid(c["name"])))" for c in disc]
    println(io, "    return ", tup(qv), ", ", tup(dv))
    println(io, "end\n")
    # guard-free month step (speed round, bulletin 3 item 1): the same cells in the same order without the month
    # range test. Valid only for T0 + DMAX <= t0 < L: every delay d is in [0, DMAX], so tc = t0 - d is in [T0, L)
    # and every guard (and every quantity's ifelse) is true; the drivers call it only there.
    println(io, "\"`month` for T0 + DMAX <= t0 < L only, where every cell's month is in range: no range tests.\"")
    println(io, "@inline function month_ng(ctx, k::K, t0::Int64, L::Int64)")
    for c in cells
        nm = jid(c["name"]); d = Int(c["delay"])
        args = join(["ctx", "k", "tc", ["u_$(jid(u))" for u in cargs[c["name"]]]...], ", ")
        wr = haskey(g.rings, c["name"]) ? (g.T0 == "0" ? "; wr_$nm(ctx, tc, v)" : "; wr_$nm(ctx, tc - $(g.T0), v)") : ""
        println(io, "    tc = t0 - $d")
        println(io, "    v = m_$nm($args)$wr; u_$nm = v")
    end
    qn = ["$QT(u_$(jid(q["cell"])))" for q in Qs]
    println(io, "    return ", tup(qn), ", ", tup(dv))
    println(io, "end\n\nend # module")
    meta = Dict("model" => S["model"], "prec" => prec, "T" => T, "P" => P, "Q" => length(Qs),
                "timing_policies" => Int(S["inputs"]["timing_policies"]), "check" => get(S, "check", nothing),
                "inputs_dir" => normpath(joinpath(dirname(abspath(path)), S["inputs"]["dir"])),
                "scalars" => Dict(f["name"] => f["value"] for f in S["inputs"]["fields"] if f["role"] == "scalar"))
    return String(take!(io)), meta
end

end
