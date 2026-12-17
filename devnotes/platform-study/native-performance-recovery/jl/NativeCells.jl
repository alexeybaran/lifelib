module NativeCells

# POC7_PILOT_CELLS
const PILOT_RECURSION = isdefined(@__MODULE__, :Cells)

export @cells, @cell, modelround

modelround(x, n) = round(x; digits=n)

# The bases author Cell bodies with bare implicit context and integer keys.
# The same parsed bodies feed both the typed recursion and the loop planner.
struct Cell
    name::Symbol
    keys::Vector{Symbol}
    result::Symbol
    body::Expr
    location::LineNumberNode
end

const SCALARS = (:Float64, :Int, :Bool)
const BANKS = (:reals, :integers, :booleans)
# Compact integer keys cover the phase and position selectors in the current
# models. Every key outside this fast window uses exact typed sparse storage.
const COMPACT_KEY_COUNT = 16

macro cell(_)
    error("@cell must be inside @cells")
end

function cell_def(fn, location)
    fn isa Expr && fn.head === :function || error("$location: expected a native function")
    signature, body = fn.args
    signature isa Expr && signature.head === :(::) ||
        error("$location: expected an explicit return type")
    call, result = signature.args
    name, args... = call.args
    keys = map(args) do arg
        arg isa Symbol && return arg
        arg isa Expr && arg.head === :(::) && arg.args[2] === :Int ||
            error("$location: Cell $name keys must be Int")
        arg.args[1]::Symbol
    end
    result in SCALARS || error("$location: unsupported Cell result type for $name")
    return Cell(name, keys, result, body, location)
end

function unwrapped(fn)
    if fn isa Expr && fn.head === :macrocall && fn.args[1] == GlobalRef(Core, Symbol("@doc"))
        return fn.args[end]
    end
    return fn
end

function revised(block, edits)
    definitions = Dict{Symbol,Cell}()
    location = LineNumberNode(0)
    for statement in block.args
        if statement isa LineNumberNode
            location = statement
            continue
        end
        statement.head === :macrocall && statement.args[1] === Symbol("@cell") ||
            error("$location: expected @cell declaration")
        cell = cell_def(statement.args[end], location)
        haskey(definitions, cell.name) && error("$location: duplicate Cell $(cell.name)")
        definitions[cell.name] = cell
    end
    helpers = Expr[]
    modified = Set{Symbol}()
    for statement in edits.args
        if statement isa LineNumberNode
            location = statement
            continue
        end
        fn = unwrapped(statement)
        fn isa Expr && fn.head === :function || error("$location: expected revision function")
        name = fn.args[1].args[1].args[1]
        if haskey(definitions, name)
            name in modified && error("$location: duplicate revision of Cell $name")
            cell = cell_def(fn, location)
            prior = definitions[name]
            (cell.keys, cell.result) == (prior.keys, prior.result) ||
                error("$location: incompatible keys or return type for Cell $name")
            push!(modified, name)
            definitions[name] = cell
        else
            push!(helpers, fn)
        end
    end
    return definitions, helpers
end

function local_names!(locals, node)
    node isa Expr || return locals
    if node.head in (:(=), :(+=), :(-=), :(*=), :(/=)) && node.args[1] isa Symbol
        push!(locals, node.args[1])
    end
    foreach(child -> local_names!(locals, child), node.args)
    return locals
end

# Rebind the implicit context. QuoteNodes are property names or symbols used
# as data and do not participate in the lookup.
function bind(node, names, refs, locals, redirect=Dict{Symbol,Symbol}())
    node isa Symbol && return node in locals ? node : node === :idx ? :(policy.row) :
        node === :data ? :(policy.data) : node in refs ? :(policy.assumptions.$node) : node
    node isa Expr || return node
    node.head in (:quote, :inert) && return node
    if node.head === :call && node.args[1] in names && node.args[1] ∉ locals
        return Expr(:call, get(redirect, node.args[1], node.args[1]), :policy, (bind(a, names, refs, locals, redirect) for a in node.args[2:end])...)
    end
    return Expr(node.head, (bind(a, names, refs, locals, redirect) for a in node.args)...)
end

struct Bank{T}
    epochs::Vector{Int32}
    values::Vector{T}
end

Bank(::Type{T}, size) where T = Bank(zeros(Int32, size), Vector{T}(undef, size))

struct Entry{T}
    epoch::Int32
    value::T
end

struct Cycle <: Exception
    cell::Symbol
    keys::Tuple
end

Base.showerror(io::IO, err::Cycle) = print(io, "Cell cycle at ", err.cell, err.keys)

mutable struct Counters
    hits::Int
    misses::Int
end

hit!(::Nothing) = nothing
miss!(::Nothing) = nothing
hit!(s::Counters) = (s.hits += 1; nothing)
miss!(s::Counters) = (s.misses += 1; nothing)

mutable struct Policy{D,A,C,P}
    data::D
    assumptions::A
    row::Int
    epoch::Int32
    width::Int
    reals::Bank{Float64}
    integers::Bank{Int}
    booleans::Bank{Bool}
    other_reals::Dict{NTuple{4,Int},Entry{Float64}}
    other_integers::Dict{NTuple{4,Int},Entry{Int}}
    other_booleans::Dict{NTuple{4,Int},Entry{Bool}}
    counters::C
    pool::P
end

cache_pool(::Any) = nothing
reset_pool!(::Nothing) = nothing

function Policy(data, assumptions, row, scalars, indexed, months; counters=nothing)
    months >= 0 || throw(ArgumentError("negative cache horizon"))
    width = months + 1
    pool = cache_pool(assumptions)
    sizes = isnothing(pool) ? scalars .+ indexed .* width : (0,0,0)
    return Policy(data, assumptions, row, Int32(1), width,
                  Bank(Float64, sizes[1]), Bank(Int, sizes[2]), Bank(Bool, sizes[3]),
                  Dict{NTuple{4,Int},Entry{Float64}}(), Dict{NTuple{4,Int},Entry{Int}}(),
                  Dict{NTuple{4,Int},Entry{Bool}}(), counters, pool)
end

function reset!(p::Policy, row)
    reset_pool!(p.pool)
    p.row = row
    if p.epoch == typemax(Int32)
        foreach(bank -> fill!(bank.epochs, 0), (p.reals, p.integers, p.booleans))
        p.epoch = Int32(1)
    else
        p.epoch += Int32(1)
    end
    empty!(p.other_reals)
    empty!(p.other_integers)
    empty!(p.other_booleans)
    return nothing
end

@inline function dense(body::F, p, bank, slot, name, keys...) where F
    state = @inbounds bank.epochs[slot]
    if state == p.epoch
        hit!(p.counters)
        return @inbounds bank.values[slot]
    end
    return dense_miss(body, p, bank, slot, state, name, keys)
end

@noinline function dense_miss(body::F, p, bank::Bank{T}, slot, state, name, keys) where {F,T}
    state == -p.epoch && throw(Cycle(name, keys))
    miss!(p.counters)
    @inbounds bank.epochs[slot] = -p.epoch
    try
        value = body(p, keys...)::T
        @inbounds bank.values[slot] = value
        @inbounds bank.epochs[slot] = p.epoch
        return value
    catch
        @inbounds bank.epochs[slot] = 0
        rethrow()
    end
end

@inline function sparse(body::F, p, bank::Dict{K,Entry{T}}, key::K, name, keys...) where {F,K,T}
    entry = get(bank, key, nothing)
    if entry !== nothing
        entry.epoch == -p.epoch && throw(Cycle(name, keys))
        hit!(p.counters)
        return entry.value
    end
    return sparse_miss(body, p, bank, key, name, keys)
end

@noinline function sparse_miss(body::F, p, bank::Dict{K,Entry{T}}, key, name, keys) where {F,K,T}
    miss!(p.counters)
    bank[key] = Entry(-p.epoch, zero(T))
    try
        value = body(p, keys...)::T
        bank[key] = Entry(p.epoch, value)
        return value
    catch
        delete!(bank, key)
        rethrow()
    end
end

# The handover uses a sentinel in the result itself. A Cell can return any Int
# (even typemin) or NaN payload. Keep an isbits tag so no payload aliases empty
# or busy. PilotCore still owns dense growth, index calculation and range reset.
if PILOT_RECURSION
    struct PilotSlot{T}
        state::UInt8
        value::T
    end
    Cells.unset(::Type{PilotSlot{T}}) where T = PilotSlot(0x00, zero(T))

    @inline function lookup(c::Cells.Cache0{PilotSlot{T}}) where T
        c.ok ? c.v : Cells.unset(PilotSlot{T})
    end
    @inline function store!(c::Cells.Cache0, entry)
        c.v = entry
        c.ok = true
    end
    @inline linear(c, keys...) = Cells.slot!(c, keys...)
    @inline function linear(c::Cells.Cache2, i, j)
        a,b = Cells.slot!(c,i,j)
        a + (b-1)*size(c.v,1)
    end
    @inline function lookup(c, keys...)
        index = linear(c, keys...)
        @inbounds c.v[index]
    end
    @inline function store!(c, entry, keys...)
        # Evaluating a recursive predecessor may resize the same cache.
        index = linear(c, keys...)
        @inbounds c.v[index] = entry
        Cells.mark!(c, index)
    end

    @inline function pilot_memo(body::F, p, c, name, ::Val{recursive}, keys::Vararg{Int,N}) where {F,recursive,N}
        entry = lookup(c, keys...)
        if entry.state == 0x02
            hit!(p.counters)
            return entry.value
        end
        entry.state == 0x01 && throw(Cycle(name, keys))
        miss!(p.counters)
        local result
        if recursive
            store!(c, PilotSlot(0x01, entry.value), keys...)
            try
                result = body(p, keys...)
            catch
                store!(c, entry, keys...)
                rethrow()
            end
        else
            result = body(p, keys...)
        end
        store!(c, PilotSlot(0x02, result), keys...)
        return result
    end
end

# Recompute the graph after applying edits, including calls through overloaded
# native helpers. An acyclic Cell needs neither an in-progress tag nor a catch.
function pilot_plan(definitions, helpers)
    graph = Dict(name => Set{Symbol}() for name in keys(definitions))
    for helper in helpers
        get!(graph, helper.args[1].args[1].args[1], Set{Symbol}())
    end
    function visit(name, node)
        node isa Expr || return
        if node.head === :call && first(node.args) in keys(graph)
            push!(graph[name], first(node.args))
        end
        foreach(a -> visit(name,a), node.args)
    end
    cells = Cells.CellDef[]
    for c in values(definitions)
        visit(c.name, c.body)
        push!(cells, Cells.CellDef(c.name, c.keys, Any[:Int for _ in c.keys], c.result, c.body))
    end
    for helper in helpers
        visit(helper.args[1].args[1].args[1], helper.args[2])
    end
    function cyclic(root, name, seen)
        name in seen && return false
        push!(seen, name)
        any(k -> k === root || cyclic(root,k,seen), graph[name])
    end
    cycles = Set(c.name for c in cells if cyclic(c.name,c.name,Set{Symbol}()))
    leaves = Cells.trivial_cells(cells, :Policy, 2)
    setdiff!(leaves, cycles)
    # The handover planner recognizes its own math helpers. Native formulas
    # express those operations directly and can also invoke authored helpers.
    function costly(x)
        x isa Expr || return false
        if x.head === :call
            op = first(x.args)
            op in (:^, :exp, :log, :expm1, :log1p) && return true
            haskey(graph,op) && !haskey(definitions,op) && return true
        end
        any(costly,x.args)
    end
    filter!(name -> !costly(definitions[name].body), leaves)
    return cycles, Dict(name=>gensym(name) for name in leaves)
end

function pilot_pool!(output, definitions)
    fields, init, clear = Expr[], Expr[], Expr[]
    for name in sort!(collect(keys(definitions)))
        c = definitions[name]
        field = Symbol(:memo_,name)
        n = length(c.keys)
        slot = :(NativeCells.PilotSlot{$(c.result)})
        cache = n == 0 ? :(NativeCells.Cells.Cache0{$slot}) :
                :(NativeCells.Cells.$(Symbol(:Cache,n)){$(c.result),$slot})
        push!(fields, :($field::$cache))
        push!(init, :($cache()))
        push!(clear, :(NativeCells.Cells.reset_cache!(pool.$field)))
    end
    push!(output.args, quote
        struct PilotPool
            $(fields...)
        end
        NativeCells.cache_pool(::Refs) = PilotPool($(init...))
        function NativeCells.reset_pool!(pool::PilotPool)
            $(clear...)
            nothing
        end
    end)
end

function emit_cells(definitions, helpers, refs)
    names = union(keys(definitions), (h.args[1].args[1].args[1] for h in helpers))
    output = Expr(:block)
    cycles, redirect = PILOT_RECURSION ? pilot_plan(definitions,helpers) :
                       (Set{Symbol}(),Dict{Symbol,Symbol}())
    PILOT_RECURSION && pilot_pool!(output, definitions)
    for helper in helpers
        signature, result = helper.args[1].args
        name, args... = signature.args
        locals = Set{Symbol}(a isa Symbol ? a : a.args[1] for a in args)
        code = bind(helper.args[2], names, refs, local_names!(locals, helper.args[2]))
        push!(output.args, :(function $name(policy::NativeCells.Policy, $(args...))::$result
            $code
        end))
    end
    scalars = zeros(Int, 3)
    indexed = zeros(Int, 3)
    for c in values(definitions)
        bank = findfirst(==(c.result), SCALARS)
        isempty(c.keys) && (scalars[bank] += 1)
    end
    scalar_offsets = zeros(Int, 3)
    for (id, name) in enumerate(sort!(collect(keys(definitions))))
        c = definitions[name]
        arity = length(c.keys)
        arity <= 3 || error("$(c.location): too many keys in $name")
        bank = findfirst(==(c.result), SCALARS)
        field = BANKS[bank]
        other = Symbol(:other_, field)
        body = gensym(name)
        locals = local_names!(Set(c.keys), c.body)
        code = bind(c.body, names, refs, locals, redirect)
        args = [:($k::Int) for k in c.keys]
        push!(output.args, :(function $body(policy::NativeCells.Policy, $(args...))::$(c.result)
            $code
        end))
        padded = vcat(c.keys, fill(0, 3 - arity))
        fallback = :(NativeCells.sparse($body, policy, policy.$other,
                                         ($id, $(padded...)), $(QuoteNode(name)), $(c.keys...)))
        access = if PILOT_RECURSION
            cache = Symbol(:memo_,name)
            call = :(NativeCells.pilot_memo($body, policy, policy.pool.$cache,
                                           $(QuoteNode(name)), Val($(name in cycles)), $(c.keys...)))
            if arity == 0
                call
            else
                # Bound dense growth before computing offsets. All other keys
                # use the existing exact sparse store, including negative keys.
                indexed[bank] += 1
                guard = :(0 <= $(first(c.keys)) < policy.width)
                for key in c.keys[2:end]
                    guard = :($guard && 0 <= $key < $COMPACT_KEY_COUNT)
                end
                :($guard ? $call : $fallback)
            end
        elseif arity == 0
            scalar_offsets[bank] += 1
            :(NativeCells.dense($body, policy, policy.$field, $(scalar_offsets[bank]), $(QuoteNode(name))))
        elseif arity == 1 || first(c.keys) === :t
            index = indexed[bank]
            capacity = COMPACT_KEY_COUNT ^ (arity - 1)
            indexed[bank] += capacity
            clock, extra... = c.keys
            guard = :(0 <= $clock < policy.width)
            slot = :($(scalars[bank] + 1) + $index * policy.width + $capacity * $clock)
            for (position, key) in enumerate(extra)
                guard = :($guard && 0 <= $key < $COMPACT_KEY_COUNT)
                slot = :($slot + $(COMPACT_KEY_COUNT ^ (length(extra) - position)) * $key)
            end
            :($guard ?
                NativeCells.dense($body, policy, policy.$field, $slot, $(QuoteNode(name)), $(c.keys...)) :
                $fallback)
        else
            fallback
        end
        push!(output.args, :(@inline $name(policy::NativeCells.Policy, $(args...)) = $access))
        if haskey(redirect,name)
            # Inline only internal reads. Direct public queries and instrumented
            # traces retain exact repeat-hit semantics for every Cell.
            push!(output.args, :(@inline function $(redirect[name])(policy::NativeCells.Policy, $(args...))
                isnothing(policy.counters) ? $body(policy, $(c.keys...)) : $name(policy, $(c.keys...))
            end))
        end
    end
    push!(output.args, :(const SCALAR_COUNTS = $(Tuple(scalars))))
    push!(output.args, :(const INDEXED_COUNTS = $(Tuple(indexed))))
    return output
end

macro cells(block)
    edits = getfield(parentmodule(__module__), :EDITS)
    defs, helpers = revised(block, edits)
    refs = Set(fieldnames(getfield(__module__, :Refs)))
    recursive = getfield(parentmodule(__module__), :RECURSIVE)
    output = recursive ? emit_cells(defs, helpers, refs) : Expr(:block)
    push!(output.args, :(const DEFINITIONS = $(QuoteNode(defs))))
    push!(output.args, :(const EDIT_HELPERS = $(QuoteNode(helpers))))
    return esc(output)
end

end
