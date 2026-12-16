module NativeCells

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
function bind(node, names, refs, locals)
    node isa Symbol && return node in locals ? node : node === :idx ? :(policy.row) :
        node === :data ? :(policy.data) : node in refs ? :(policy.assumptions.$node) : node
    node isa Expr || return node
    node.head in (:quote, :inert) && return node
    if node.head === :call && node.args[1] in names && node.args[1] ∉ locals
        return Expr(:call, node.args[1], :policy, (bind(a, names, refs, locals) for a in node.args[2:end])...)
    end
    return Expr(node.head, (bind(a, names, refs, locals) for a in node.args)...)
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

mutable struct Policy{D,A,C}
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
end

function Policy(data, assumptions, row, scalars, indexed, months; counters=nothing)
    months >= 0 || throw(ArgumentError("negative cache horizon"))
    width = months + 1
    sizes = scalars .+ indexed .* width
    return Policy(data, assumptions, row, Int32(1), width,
                  Bank(Float64, sizes[1]), Bank(Int, sizes[2]), Bank(Bool, sizes[3]),
                  Dict{NTuple{4,Int},Entry{Float64}}(), Dict{NTuple{4,Int},Entry{Int}}(),
                  Dict{NTuple{4,Int},Entry{Bool}}(), counters)
end

function reset!(p::Policy, row)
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

function emit_cells(definitions, helpers, refs)
    names = union(keys(definitions), (h.args[1].args[1].args[1] for h in helpers))
    output = Expr(:block)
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
        code = bind(c.body, names, refs, locals)
        args = [:($k::Int) for k in c.keys]
        push!(output.args, :(function $body(policy::NativeCells.Policy, $(args...))::$(c.result)
            $code
        end))
        padded = vcat(c.keys, fill(0, 3 - arity))
        fallback = :(NativeCells.sparse($body, policy, policy.$other,
                                         ($id, $(padded...)), $(QuoteNode(name)), $(c.keys...)))
        access = if arity == 0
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
