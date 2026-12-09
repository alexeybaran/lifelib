# Review experiment: "relationships in, one scheduled native loop out" as a Julia macro.
# This is the technique of the study's hybrid (static scheduling, section 3a) without a separate
# engine: the macro reads the relationships, checks them, derives the order, and emits ordinary
# Julia code that the Julia compiler turns into machine code.
#
#   @relmodel name begin
#       @inputs a b ...                 one value per instrument
#       @series r ...                   one value per month, r[t+1] is month t
#       @params p ...                   anything else, passed through untouched (a scalar, a table)
#       @aux d(t) = kernel(r(t), p)     a per-month value of any type (a table); not an output
#       x(t) = t == 0 ? a : x(t-1) + y(t)          a per-instrument variable
#       @total s(t) = sum_over(x(t) * b)           a total (one number per month)
#   end
# defines  name(T; a, b, r) -> NamedTuple of the totals, each a vector over months 1..T.
#
# Checked when the macro expands (before any number): unknown variable, circular definition
# inside a month, lag outside t-1..t, x(-1) needed at t = 0, a total reading a per-instrument
# value outside sum_over, a duplicate definition.
# Per-instrument bodies are ordinary scalar Julia: `a > 0 ? p : q`, `t % 12 == 0`, a `while`,
# or a call of any Julia function (a kernel) are all allowed and compile into the loop.
# Sums are taken in index order (the study's numerical contract).
module RelModel
export @relmodel
"Code generation switch: SIMD loop with sums taken after it (default), or one scalar loop."
const SIMD = Ref(get(ENV, "RELMODEL_SIMD", "1") == "1")

unblock(e) = e isa Expr && e.head == :block ?
    (a = filter(x -> !(x isa LineNumberNode), e.args); length(a) == 1 ? unblock(a[1]) : Expr(:block, a...)) : e

function toffset(a)
    a == :t && return 0
    a isa Expr && a.head == :call && length(a.args) == 3 && a.args[1] in (:-, :+) && a.args[2] == :t && a.args[3] isa Integer &&
        return a.args[1] == :- ? -a.args[3] : a.args[3]
    return nothing
end

function scan(e, who, mode, D, refs, sums, insum)
    if e isa Symbol
        e in D.inputs || return e
        (D.total[who] && !insum) && error("$who: the per-instrument input `$e` is read in a total outside sum_over")
        return :($e[i])
    elseif e isa Expr
        if e.head == :call && length(e.args) == 2 && toffset(e.args[2]) !== nothing && e.args[1] isa Symbol
            f, off = e.args[1], toffset(e.args[2])
            if f in D.series
                return :($f[t+$(1 + off)])
            end
            haskey(D.total, f) || error("$who: unknown variable `$f`")
            off in (0, -1) || error("$who: $f(t$(off > 0 ? "+" : "")$off) is outside the window t-1..t")
            mode == :init && off == -1 && error("$who(0) needs $f(-1), which does not exist")
            (D.total[who] && !D.total[f] && !insum) && error("$who: a total reads the per-instrument variable `$f` outside sum_over")
            push!(refs, (f, off, insum))
            return Expr(:REF, f, off)
        elseif e.head == :call && e.args[1] == :sum_over
            D.total[who] || error("$who: sum_over is only allowed in a @total")
            push!(sums, scan(e.args[2], who, mode, D, refs, sums, true))
            return Expr(:SUM, who, length(sums))
        end
        first = e.head == :call ? 2 : 1
        return Expr(e.head, e.args[1:first-1]..., (scan(a, who, mode, D, refs, sums, insum) for a in e.args[first:end])...)
    end
    return e
end

function analyse(D, bodies, mode, roots)
    info = Dict{Symbol,Any}(); order = Symbol[]; active = Symbol[]
    function visit(v)
        haskey(info, v) && return
        v in active && error("circular definition within one month: " * join(vcat(active[findfirst(==(v), active):end], v), " -> "))
        push!(active, v)
        refs = Tuple{Symbol,Int,Bool}[]; sums = Any[]
        ex = scan(bodies[v], v, mode, D, refs, sums, false)
        for (f, off, _) in refs
            off == 0 && visit(f)
        end
        cur(pred) = [info[f].level for (f, off, s) in refs if off == 0 && pred(s)]
        level = D.total[v] ? max(maximum(cur(!); init=0), isempty(sums) ? 0 : 1 + maximum(cur(identity); init=0)) : maximum(cur(x -> true); init=0)
        sumlevel = maximum(cur(identity); init=0)
        info[v] = (ex=ex, refs=refs, sums=sums, level=level, sumlevel=sumlevel)
        pop!(active); push!(order, v)
    end
    foreach(visit, roots)
    return info, order
end

sym(v, s) = Symbol(v, "__", s)

function emit(D, info, order, state)
    isempty(order) && return Expr(:block)
    needarr = Set(v for v in order if !D.total[v] && (v in state ||
        any(f == v && off == 0 && (s || info[w].level != info[v].level) for w in order for (f, off, s) in info[w].refs if !(s && info[w].sumlevel == info[v].level))))
    function res(e, lev)
        e isa Expr || return e
        if e.head == :REF
            f, off = e.args
            D.total[f] && return off == 0 ? sym(f, :c) : sym(f, :p)
            off == -1 && return :($(sym(f, :prev))[i])
            return info[f].level == lev ? sym(f, :c) : :($(sym(f, :cur))[i])
        elseif e.head == :SUM
            return sym(e.args[1], Symbol(:sum, e.args[2]))
        end
        return Expr(e.head, (res(a, lev) for a in e.args)...)
    end
    out = Expr(:block)
    for lev in 0:maximum(info[v].level for v in order)
        for v in order                                    # totals of this level, in order
            D.total[v] && info[v].level == lev && push!(out.args, v in D.aux ? :($(sym(v, :c)) = $(res(info[v].ex, lev))) :
                :($(sym(v, :c)) = convert(F, $(res(info[v].ex, lev)))))
        end
        body = Expr(:block); after = Expr(:block)
        for v in order                                    # per-instrument variables of this level: one fused loop
            (!D.total[v] && info[v].level == lev) || continue
            push!(body.args, :($(sym(v, :c)) = $(res(info[v].ex, lev))))
            v in needarr && push!(body.args, :($(sym(v, :cur))[i] = $(sym(v, :c))))
        end
        for v in order, (k, s) in enumerate(info[v].sums) # arguments of sums that can be formed here
            info[v].sumlevel == lev || continue
            tmp, acc = sym(v, Symbol(:tmp, k)), sym(v, Symbol(:sum, k))
            if SIMD[]      # keep the sum out of the loop so that the loop can use SIMD; add up in index order after it
                push!(body.args, :($tmp[i] = $(res(s, lev))))
                push!(after.args, :($acc = zero(F)), quote
                    for i in 1:n
                        $acc += $tmp[i]
                    end
                end)
            else           # one scalar loop; the sum is accumulated inside it, still in index order
                push!(out.args, :($acc = zero(F)))
                push!(body.args, :($acc += $(res(s, lev))))
            end
        end
        isempty(body.args) || push!(out.args, SIMD[] ? quote
            @simd ivdep for i in 1:n
                $body
            end
        end : quote
            for i in 1:n
                $body
            end
        end)
        append!(out.args, after.args)
    end
    return out, needarr
end

function build(fname, blk)
    D = (inputs=Symbol[], series=Symbol[], params=Symbol[], aux=Set{Symbol}(), total=Dict{Symbol,Bool}())
    init = Dict{Symbol,Any}(); step = Dict{Symbol,Any}(); names = Symbol[]
    for st in blk.args
        st isa LineNumberNode && continue
        total = false
        if st isa Expr && st.head == :macrocall
            rest = filter(x -> !(x isa LineNumberNode), st.args[2:end])
            st.args[1] == Symbol("@inputs") && (append!(D.inputs, rest); continue)
            st.args[1] == Symbol("@series") && (append!(D.series, rest); continue)
            st.args[1] == Symbol("@params") && (append!(D.params, rest); continue)
            st.args[1] in (Symbol("@total"), Symbol("@aux")) || error("unknown directive $(st.args[1])")
            total = true; aux = st.args[1] == Symbol("@aux"); st = rest[1]
            aux && push!(D.aux, st.args[1].args[1])
        end
        (st isa Expr && st.head in (:(=), :function) && st.args[1] isa Expr && st.args[1].head == :call && st.args[1].args[2:end] == [:t]) ||
            error("expected `name(t) = ...`, got: $st")
        name = st.args[1].args[1]; body = unblock(st.args[2])
        haskey(D.total, name) && error("variable `$name` is defined twice")
        split = body isa Expr && body.head == :if && body.args[1] == :(t == 0)
        init[name], step[name] = split ? (unblock(body.args[2]), unblock(body.args[3])) : (body, body)
        D.total[name] = total; push!(names, name)
    end
    sinfo, sorder = analyse(D, step, :step, names)
    state = Set(f for v in names for (f, off, _) in sinfo[v].refs if off == -1)
    iinfo, iorder = analyse(D, init, :init, sort!(collect(state)))
    stepcode, sarr = emit(D, sinfo, sorder, state)
    initcode, iarr = emit(D, iinfo, iorder, state)
    arrays = union(sarr, iarr, filter(v -> !D.total[v], state))
    alloc = Expr(:block)
    for v in arrays
        push!(alloc.args, :($(sym(v, :cur)) = zeros(F, n)), :($(sym(v, :prev)) = zeros(F, n)))
    end
    for (info, order) in ((sinfo, sorder), (iinfo, iorder)), v in order, k in eachindex(info[v].sums)
        push!(alloc.args, :($(sym(v, Symbol(:tmp, k))) = zeros(F, n)))
    end
    roll = Expr(:block)
    for v in state
        push!(roll.args, D.total[v] ? :($(sym(v, :p)) = $(sym(v, :c))) : :(($(sym(v, :prev)), $(sym(v, :cur))) = ($(sym(v, :cur)), $(sym(v, :prev)))))
    end
    totals = [v for v in names if D.total[v] && !(v in D.aux)]
    record = Expr(:block, (:($(sym(v, :out))[t] = $(sym(v, :c))) for v in totals)...)
    outalloc = Expr(:block, (:($(sym(v, :out)) = zeros(F, T)) for v in totals)...)
    result = Expr(:tuple, (Expr(:(=), v, sym(v, :out)) for v in totals)...)
    kw = Expr(:parameters, D.inputs..., D.series..., D.params...)
    return quote
        function $fname($kw, T::Int)
            n = length($(D.inputs[1]))
            F = promote_type(Float64, $((:(eltype($x)) for x in vcat(D.inputs, D.series))...))
            $alloc; $outalloc
            @inbounds begin
                t = 0
                $initcode
                $roll
                for t in 1:T
                    $stepcode
                    $record
                    $roll
                end
            end
            return $result
        end
    end
end

macro relmodel(fname, blk)
    esc(build(fname, blk))
end
end # module
using .RelModel
