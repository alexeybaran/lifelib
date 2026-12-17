# Private report processes only. Queries keep the checked, fully memoized
# public methods. This variant reuses PilotCore's own projection item pool.
mutable struct SpaceWorker{D,M}
    data::D
    model::M
end

function checked_space_fallback(m, continuous, discrete, data, refs, months, reason)
    println(stderr, "PilotPool fallback: ", reason)
    bound = NativeCells.emit_cells(m.DEFINITIONS, m.EDIT_HELPERS, Set(fieldnames(typeof(refs))))
    Core.eval(m, bound)
    code = make_report(m, continuous, discrete)
    pushfirst!(code.args, :(const RECURSIVE_BACKEND = :PilotPool))
    return code, () -> Base.invokelatest(() -> NativeCells.Policy(data,refs,0,
                                            m.SCALAR_COUNTS,m.INDEXED_COUNTS,months))
end

# PilotCore's dense growth must never be driven by an unbounded identifier.
# Even with a proved schedule, check actual coordinates before slot arithmetic.
@inline function space_slot!(cache, first::Int, rest::Vararg{Int,N}) where N
    0 <= first < 4096 || throw(ArgumentError("unsupported dense key $first"))
    all(k -> 0 <= k < NativeCells.COMPACT_KEY_COUNT, rest) ||
        throw(ArgumentError("unsupported dense key $rest"))
    NativeCells.Cells.slot!(cache, first, rest...)
end

# A pooled Projection item holds a typed reference to its own model's power
# bank. The item registry and the bank have exactly one owner per worker.
struct SpacePowerBank
    powers::Vector{Tuple{Float64,Float64,Bool,Float64}}
end
SpacePowerBank(n::Int) = SpacePowerBank(fill((NaN,NaN,false,NaN),n))

space_wide() = isdefined(@__MODULE__, :POC7_WIDE) && getfield(@__MODULE__, :POC7_WIDE) === true
space_replay() = isdefined(@__MODULE__, :POC7_REPLAY) && getfield(@__MODULE__, :POC7_REPLAY) === true

# Use the toolkit's native numerical helpers for the same operations in
# the effective Cell declarations. Keep helper arguments, quoted code and
# the original revision tree intact. No per-site power cache in replay.
function replay_math!(expr)
    expr isa Expr && !(expr.head in (:inert, :quote)) || return expr
    foreach(replay_math!, expr.args)
    if Meta.isexpr(expr, :call, 3)
        if expr.args[1] === :^
            expr.args[1] = GlobalRef(NativeCells.Cells, :pypow)
        elseif expr.args[1] === :modelround
            expr.args[1] = GlobalRef(NativeCells.Cells, :pyround)
        end
    end
    return expr
end

# Only capture immutable scalar references in a single typed method. A
# closure over another helper, Cell or shadowed name stays on PilotPool.
function space_captures!(helpers, defs, refs, context)
    captures = Dict{Symbol,Vector{Symbol}}()
    names = [h.args[1].args[1].args[1] for h in helpers]
    function symbols!(s, node)
        if node isa Symbol
            push!(s, node)
        elseif node isa Expr && !(node.head in (:inert,:quote))
            foreach(x -> symbols!(s,x), node.args)
        end
        return s
    end
    for (name, method) in zip(names,helpers)
        body = method.args[2]
        used = symbols!(Set{Symbol}(),body)
        refnames = sort!(collect(intersect(used,context)))
        isempty(refnames) && continue
        all(k -> hasfield(typeof(refs),k) && getfield(refs,k) isa Union{Float64,Int,Bool},refnames) ||
            return nothing
        count(==(name),names) == 1 || return nothing
        sig = method.args[1].args[1]
        args = Set{Symbol}(a isa Symbol ? a : a.args[1] for a in sig.args[2:end])
        isempty(intersect(NativeCells.local_names!(args,body),refnames)) || return nothing
        captures[name] = refnames
        for key in refnames
            T = fieldtype(typeof(refs),key)
            push!(sig.args, :($key::$T))
        end
    end
    isempty(captures) && return captures
    for method in helpers
        used = symbols!(Set{Symbol}(),method.args[2])
        isempty(intersect(used,keys(captures))) || return nothing
    end
    for c in values(defs)
        used = symbols!(Set{Symbol}(),c.body)
        locals = NativeCells.local_names!(Set(c.keys),c.body)
        for (name,params) in captures
            name in used || continue
            (name in locals || !isempty(intersect(locals,params))) && return nothing
        end
    end
    captures
end

function space_bind!(node,captures)
    node isa Expr && !(node.head in (:quote,:inert)) || return
    foreach(x -> space_bind!(x,captures),node.args)
    if node.head === :call && haskey(captures,first(node.args))
        append!(node.args,captures[first(node.args)])
    end
end

# A conditional may expose a read earlier than its declared history depth.
# Use checked recursive evaluation for that branch so a demanded negative
# key is diagnosed by the original native dependency chain.
function early_read(node, defs)
    node isa Expr || return false
    if node.head === :if
        condition = node.args[1]
        if Meta.isexpr(condition,:call,3) && condition.args[1] === :>= &&
                condition.args[2] === :t && condition.args[3] isa Int
            start = condition.args[3]
            function before(x)
                x isa Expr || return false
                if x.head === :call && length(x.args) >= 2 && haskey(defs, x.args[1])
                    arg = x.args[2]
                    if Meta.isexpr(arg,:call,3) && arg.args[1] === :- && arg.args[2] === :t &&
                            arg.args[3] isa Int && arg.args[3] > start
                        return true
                    end
                end
                any(before,x.args)
            end
            before(node.args[2]) && return true
        end
    end
    return any(x -> early_read(x,defs),node.args)
end

space_turbo() = space_wide() && isdefined(@__MODULE__, :POC7_TURBO) &&
                getfield(@__MODULE__, :POC7_TURBO) === true

# Turn a finite selector into the name of a one-key Cell. Require proof
# for all its uses, including forwarding through a second selector Cell.
# Any dynamic call keeps that entire family on PilotCore's normal Cache2.
function split_selectors(defs, refs, columns, context)
    split = Dict{Tuple{Symbol,Int},Symbol}()
    ismutabletype(typeof(refs)) && return defs,split
    names = Set(c.name for c in values(defs) if length(c.keys)==2 && is_timed(c) &&
                !(last(c.keys) in NativeCells.local_names!(Set{Symbol}(),c.body)))
    constants = Dict(k => getfield(refs,k) for k in fieldnames(typeof(refs))
                     if getfield(refs,k) isa Int)
    valid(n) = n isa Int && 0 <= n < NativeCells.COMPACT_KEY_COUNT
    function environment(c)
        locals = NativeCells.local_names!(Set(c.keys),c.body)
        Dict(k=>v for (k,v) in constants if !(k in locals))
    end
    function selected(x,env)
        x isa Symbol ? get(env,x,nothing) : x
    end
    # A forwarding edge is admissible only if its source survives as well.
    while true
        prior = length(names)
        for c in values(defs)
            env = environment(c)
            function visit(node)
                node isa Expr && !(node.head in (:quote,:inert)) || return
                if node.head === :call && first(node.args) in names
                    key = last(node.args)
                    if !valid(selected(key,env)) && !(c.name in names && key === last(c.keys))
                        delete!(names,first(node.args))
                    end
                end
                foreach(visit,node.args)
            end
            visit(c.body)
        end
        length(names)==prior && break
    end
    isempty(names) && return defs,split
    pending = Tuple{Symbol,Int}[]
    function register(name,key)
        get!(split,(name,key)) do
            push!(pending,(name,key))
            label = Symbol("#selector#",name,"#",key)
            label in context && error("generated Cell name collision")
            label
        end
    end
    for col in columns
        name = Symbol(first(col))
        name in names || continue
        length(col)==2 || return defs,empty!(split)
        key = tryparse(Int,last(col))
        isnothing(key) && (key = get(constants,Symbol(last(col)),nothing))
        valid(key) || return defs,empty!(split)
        register(name,key)
    end
    function lower(node,env)
        node isa Expr && !(node.head in (:quote,:inert)) || return node
        if node.head === :call && first(node.args) in names
            f = register(first(node.args),selected(last(node.args),env))
            return Expr(:call,f,lower(node.args[2],env))
        end
        Expr(node.head,(lower(child,env) for child in node.args)...)
    end
    out = empty(defs)
    for c in values(defs)
        c.name in names && continue
        body = lower(c.body,environment(c))
        out[c.name] = NativeCells.Cell(c.name,c.keys,c.result,body,c.location)
    end
    while !isempty(pending)
        item = pop!(pending)
        name,key = item
        c = defs[name]
        selector = last(c.keys)
        env = environment(c)
        env[selector] = key
        body = lower(reduce_branches(c.body,env),env)
        pushfirst!(body.args,:($selector = $key))
        label = split[item]
        out[label] = NativeCells.Cell(label,[:t],c.result,body,c.location)
    end
    out,split
end

function space_declarations(m, refs, columns)
    defs = copy(m.DEFINITIONS)
    helpers = Expr[]
    methods = m.EDIT_HELPERS
    names = [h.args[1].args[1].args[1] for h in methods]
    context = union(Set(keys(defs)), Set(fieldnames(typeof(refs))), Set([:data,:idx]))
    # A unique typed time helper becomes an ordinary native Cell. Non-time
    # helpers may stay functions only if they need no implicit item context.
    for (name, method) in zip(names, methods)
        signature, result = method.args[1].args
        if signature.args[2:end] == [:(t::Int)] && result in NativeCells.SCALARS &&
                count(==(name),names) == 1
            defs[name] = NativeCells.cell_def(method, method.args[2].args[1])
            push!(context, name)
        else
            push!(helpers, method)
        end
    end
    function external(x)
        x isa Symbol && return x in context
        x isa Expr && return any(external,x.args)
        false
    end
    replay = space_replay()
    wide = space_wide() || replay
    captures = Dict{Symbol,Vector{Symbol}}()
    if any(h -> external(h.args[2]), helpers)
        wide || return nothing
        helpers = deepcopy(helpers)
        captures = space_captures!(helpers, defs, refs, context)
        isnothing(captures) && return nothing
    end
    function oversized(x)
        x isa Expr || return false
        if x.head === :call && haskey(defs,first(x.args))
            args = x.args[2:end]
            length(args) == length(defs[first(x.args)].keys) || return true
            for (i,key) in enumerate(args)
                v = key isa Symbol && hasfield(typeof(refs),key) ? getproperty(refs,key) : key
                v isa Integer && !(0 <= v < (i == 1 ? 4096 : NativeCells.COMPACT_KEY_COUNT)) && return true
            end
        end
        any(oversized,x.args)
    end
    decls = Expr(:block)
    counts = Dict(:powers=>0)
    # cache_powers! targets a binding named p. Do not shadow source names.
    reserved(x) = x === :p || x === :scheduled_power || (x isa Expr && any(reserved,x.args))
    if wide && !replay && (any(reserved,context) || any(c -> :p in c.keys || reserved(c.body),values(defs)))
        return nothing
    end
    split = Dict{Tuple{Symbol,Int},Symbol}()
    if space_turbo() && !replay
        any(c -> oversized(c.body) || early_read(c.body,defs),values(defs)) && return nothing
        defs,split = split_selectors(defs,refs,columns,context)
    end
    # PilotCore gives each declared Cell one cache in declaration order.
    # Preserve keyed calls, including forwarded selectors, as Cache2/Cache3.
    order(c) = replay ? (c.location.file === Symbol("revision.jl"), c.location.line, c.name) : c.name
    for c in sort!(collect(values(defs)); by=order)
        length(c.keys) <= 3 && !oversized(c.body) || return nothing
        args = [:($k::Int) for k in c.keys]
        body = c.body
        if wide
            early_read(body,defs) && return nothing
            body = deepcopy(body)
            isempty(captures) || space_bind!(body,captures)
            body = replay ? replay_math!(body) : cache_powers!(body,counts)
        end
        push!(decls.args, :(@cell function $(c.name)($(args...))::$(c.result)
            $body
        end))
    end
    if counts[:powers] > 0
        pushfirst!(decls.args, :(@itemref p::SpacePowerBank = PowerSites(idx)))
    end
    return decls, helpers, counts[:powers], split
end

function space_report(m, continuous, discrete, data, refs, months)
    function fallback(reason)
        space_replay() && error("PilotCore replay unavailable: $reason")
        return checked_space_fallback(m,continuous,discrete,data,refs,months,reason)
    end
    0 <= months < 4096 || return fallback("horizon")
    declarations = space_declarations(m, refs, vcat(continuous,discrete))
    isnothing(declarations) && return fallback("key or helper context")
    decls, helpers, sites, split = declarations
    # Prove the time/key graph independently of the demand implementation.
    # No scheduled step is installed. A genuine cycle must not enter the
    # unguarded recursive macro. Unknown dependencies use checked recursion.
    try
        scheduled_report(m, continuous, discrete, data, refs, months)
    catch ex
        ex isa ScheduleError || rethrow()
        return fallback(sprint(showerror, ex))
    end
    cells = NativeCells.Cells
    if space_replay()
        cells.INLINE_LIMIT[] = 0
        cells.SHARE[] && error("PilotCore replay requires per-item caches")
    else
        cells.INLINE_LIMIT[] = 2
    end
    Core.eval(m, :(const Cells = $cells))
    Core.eval(m, :(const slot! = $space_slot!))
    Core.eval(m, :(using .Cells))
    holder = Expr(:block)
    if sites > 0
        Core.eval(m, :(const SpacePowerBank = $SpacePowerBank))
        # Bind the power implementation to the artifact even though the
        # default recursive identity does not otherwise include loop.jl.
        engine = bytes2hex(sha256(read("loop.jl")))
        holder = quote
            const POWER_ENGINE = $engine
            const POWER_SITES = $sites
            function Cells.space_item(model::Model, ::Val{:PowerSites}, ::Int)
                bank = get!(model.holders, :PowerSites) do
                    SpacePowerBank(POWER_SITES)
                end
                return bank::SpacePowerBank
            end
        end
    end
    writes = Expr[]
    for (field, columns) in ((:values, continuous), (:discrete, discrete))
        for (index, col) in enumerate(columns)
            name, extra... = col
            args = map(extra) do a
                key = tryparse(Int,a)
                isnothing(key) ? :(model.R.$(Symbol(a))) : key
            end
            method = Symbol(name)
            if !isempty(split) && length(extra)==1
                key = tryparse(Int,only(extra))
                isnothing(key) && (key = getproperty(refs,Symbol(only(extra))))
                if haskey(split,(method,key))
                    method = split[(method,key)]
                    args = []
                end
            end
            push!(writes, :(for t in 0:h-1
                $field[t+1,$index,i] = $method(it,t,$(args...))
            end))
        end
    end
    code = quote
        const RECURSIVE_BACKEND = :PilotCoreSpace
        $(helpers...)
        @space Projection(idx) $decls
        @model Model Projection(1)
        $(holder.args...)
        function report!(p, values, discrete, ids, i, row)
            # Pooled items retain their book. Never rekey an item from another
            # book when the independent alternate-input verifier swaps data.
            if p.model.D !== p.data
                p.model = Model(p.model.R,p.data)
            end
            model = p.model
            it = Cells.space_item(model, Val(:Projection), row)
            try
                h = proj_len(it)
                0 <= h <= size(values,1) || error("invalid projection length")
                ids[i] = point_id(it)
                $(writes...)
            finally
                Cells.release!(model, Val(:Projection))
            end
            nothing
        end
    end
    return code, () -> SpaceWorker(data, Base.invokelatest(() -> m.Model(refs,data)))
end
