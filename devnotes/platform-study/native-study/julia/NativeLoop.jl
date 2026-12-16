# Direct native calls implement the demand part of the compiled month loop.
# Offsets within each typed bank are constants emitted by the Cell macro.
struct LoopTag
    a::Int32
    b::Int32
    c::Int32
    epoch::Int32
end

struct LoopBank{T}
    tags::Vector{LoopTag}
    values::Vector{T}
end

LoopBank(::Type{T}, n) where T = LoopBank(fill(LoopTag(0, 0, 0, 0), n), Vector{T}(undef, n))

struct RecursiveBank{T}
    epochs::Vector{Int32}
    values::Vector{T}
end

RecursiveBank(::Type{T}, n) where T = RecursiveBank(zeros(Int32, n), Vector{T}(undef, n))

mutable struct LoopPolicy{D,A,R}
    data::D
    assumptions::A
    row::Int
    epoch::Int32
    f64::LoopBank{Float64}
    integer::LoopBank{Int}
    boolean::LoopBank{Bool}
    recursive::R
    width::Int
end

function LoopPolicy(data, assumptions, row, sizes; recursive_counts=nothing, months=0)
    width = months + 16
    recursive = recursive_counts === nothing ? nothing :
        (RecursiveBank(Float64, width * recursive_counts[1]), RecursiveBank(Int, width * recursive_counts[2]),
         RecursiveBank(Bool, width * recursive_counts[3]))
    LoopPolicy(data, assumptions, row, Int32(1), LoopBank(Float64, sizes[1]),
               LoopBank(Int, sizes[2]), LoopBank(Bool, sizes[3]), recursive, width)
end

function reset!(policy::LoopPolicy, row)
    policy.row = row
    if policy.epoch == typemax(Int32)
        for bank in (policy.f64, policy.integer, policy.boolean)
            fill!(bank.tags, LoopTag(0, 0, 0, 0))
        end
        if policy.recursive !== nothing
            foreach(bank -> fill!(bank.epochs, 0), policy.recursive)
        end
        policy.epoch = Int32(1)
    else
        policy.epoch += Int32(1)
    end
end

@inline function loop_slot(bank::LoopBank{T}, offset, policy, body::F, keys::Vararg{Int,N}) where {T,F,N}
    a = N == 0 ? Int32(0) : Int32(keys[1])
    b = N < 2 ? Int32(0) : Int32(keys[2])
    c = N < 3 ? Int32(0) : Int32(keys[3])
    slot = offset + 1
    if N == 1
        slot += a & 63
    elseif N == 2
        slot += (a & 63) * 16 + (b & 15)
    elseif N == 3
        slot += (a & 63) * 256 + (b & 15) * 16 + (c & 15)
    end
    tag = @inbounds bank.tags[slot]
    if tag.epoch == policy.epoch && tag.a == a && tag.b == b && tag.c == c
        return @inbounds bank.values[slot]
    end
    return fill_loop_slot!(bank, slot, policy, tag.epoch, a, b, c, body, keys)
end

struct LoopOverlap <: Exception end

@inline function recursive_slot(fallback, offset, policy, bankid, ordinal, body::F, month::Int) where F
    index = month + 9
    if policy.recursive !== nothing && 1 <= index <= policy.width
        bank = policy.recursive[bankid]
        slot = ordinal * policy.width + index
        state = @inbounds bank.epochs[slot]
        state == policy.epoch && return @inbounds bank.values[slot]
        return fill_recursive_slot!(bank, slot, policy, state, body, month)
    end
    return loop_slot(fallback, offset, policy, body, month)
end

@noinline function fill_recursive_slot!(bank::RecursiveBank{T}, slot, policy, state, body::F, month) where {T,F}
    state == -policy.epoch && throw(LoopOverlap())
    @inbounds bank.epochs[slot] = -policy.epoch
    value = body(policy, month)
    @inbounds bank.values[slot] = value
    @inbounds bank.epochs[slot] = policy.epoch
    return value::T
end

@noinline function fill_loop_slot!(bank::LoopBank{T}, slot, policy, state, a, b, c, body::F, keys) where {T,F}
    epoch = policy.epoch
    state == -epoch && throw(LoopOverlap())
    @inbounds bank.tags[slot] = LoopTag(a, b, c, -epoch)
    if policy.recursive !== nothing
        # A failed recursive projection discards its epoch. Scheduled warm-ups
        # may catch a speculative error and retry the same slot in this epoch.
        value = body(policy, keys...)
        @inbounds bank.values[slot] = value
        @inbounds bank.tags[slot] = LoopTag(a, b, c, epoch)
        return value::T
    end
    try
        value = body(policy, keys...)
        @inbounds bank.values[slot] = value
        @inbounds bank.tags[slot] = LoopTag(a, b, c, epoch)
        return value::T
    catch
        @inbounds bank.tags[slot] = LoopTag(0, 0, 0, 0)
        rethrow()
    end
end

function loop_body_method(cell, names, refs)
    locals = local_names!(Set(cell.args), cell.body)
    code = bind(cell.body, names, refs, locals)
    args = [:($a::Int) for a in cell.args]
    name = Symbol(:body_, cell.name)
    return quote
        @noinline function $name(policy::NativeCells.LoopPolicy, $(args...))::$(cell.result)
            $code
        end
    end
end

function history_statements(cells, names, refs)
    code = Expr[]
    function visit(node)
        node isa Expr || return
        if node.head === :call && length(node.args) >= 2 && node.args[1] in names
            name, when, extra... = node.args
            if when isa Expr && when.head === :call && length(when.args) == 3 &&
               when.args[1] === :- && when.args[2] === :t && when.args[3] isa Integer
                if all(key -> key isa Integer || key in refs, extra)
                    keys = [key isa Integer ? key : :(policy.assumptions.$key) for key in extra]
                    push!(code, Expr(:call, name, :policy, :month, keys...))
                elseif extra == [:i] && :subaccount_id in names
                    push!(code, :(for key in 0:(subaccount_count(policy) - 1)
                        $name(policy, month, subaccount_id(policy, key))
                    end))
                end
            end
        end
        foreach(visit, node.args)
    end
    foreach(cell -> visit(cell.body), cells)
    return unique(code)
end

function direct_methods!(output, cells, names, refs)
    sizes = [0, 0, 0]
    recursive_counts = [0, 0, 0]
    for cell in cells
        push!(output.args, loop_body_method(cell, names, refs))
        bank = findfirst(==(cell.result), (:Float64, :Int, :Bool))
        field = (:f64, :integer, :boolean)[bank]
        offset = sizes[bank]
        sizes[bank] += (1, 64, 1024, 16384)[length(cell.args) + 1]
        args = [:($a::Int) for a in cell.args]
        body = Symbol(:body_, cell.name)
        lookup = if length(args) == 1
            ordinal = recursive_counts[bank]
            recursive_counts[bank] += 1
            :(NativeCells.recursive_slot(policy.$field, $offset, policy, $bank, $ordinal, $body, $(only(cell.args))))
        else
            :(NativeCells.loop_slot(policy.$field, $offset, policy, $body, $(cell.args...)))
        end
        push!(output.args, :(@inline $(cell.name)(policy::NativeCells.LoopPolicy, $(args...)) = $lookup))
    end
    push!(output.args, :(const LOOP_SIZES = $(Tuple(sizes))))
    push!(output.args, :(const RECURSIVE_COUNTS = $(Tuple(recursive_counts))))
    push!(output.args, :(const LOOP_SIGNATURES = $(QuoteNode([(cell.name, Tuple(cell.args), cell.result) for cell in cells]))))
    push!(output.args, :(const LOOP_HISTORY = $(QuoteNode(history_statements(cells, names, refs)))))
end

include("TemporalSchedule.jl")

# The warm-up order is a conservative union of conditional paths. Domain
# errors in unused speculative Cells only matter if an output reads them.
@noinline function warm_cell(cell::F, policy, args...) where F
    try
        cell(policy, args...)
    catch error
        error isa Union{ArgumentError,BoundsError,DivideError,DomainError,ErrorException,OverflowError} || rethrow()
    end
    return nothing
end

function month_program(model, inputs, schedule=nothing; warm=true)
    spec = inputs.metadata
    calls = get(spec, "calls", Dict())
    writes = map(enumerate(spec["quantities"])) do (q, quantity)
        cell, extra... = get(calls, quantity, [quantity])
        keys = [a isa Int ? a : inputs.assumptions[a] for a in extra]
        root = Key(model.CELL_IDS[cell], 0, keys...)
        delay = schedule === nothing ? 0 : get(schedule.delays, root, 0)
        month = :(tick - $delay)
        call = Expr(:call, Symbol(cell), :policy, month, keys...)
        return :(if 0 <= $month < horizon
            @inbounds result[$month + 1, $q] = Float64($call)
        end)
    end
    has_funds = haskey(model.CELL_IDS, "subaccount_id")
    if schedule === nothing
        history = warm ? [:(let month = tick; $statement; end) for statement in model.LOOP_HISTORY] : Expr[]
        flush = 0
        initialise = nothing
    else
        history = Expr[]
        for instance in schedule.order
            # Same-tick dependencies are direct calls from historical producers.
            instance.state && instance.depth > 0 || continue
            key = instance.key
            name, args, _ = model.LOOP_SIGNATURES[key.id]
            month = :(tick - $(instance.delay))
            call = Expr(:call, :(NativeCells.warm_cell), name, :policy, month, Int.((key.b, key.c)[1:(length(args)-1)])...)
            covered = has_funds && length(args) > 1 && args[2] === :i && 0 <= key.b < 64 ?
                :(funds & $(UInt64(1) << key.b) != 0) : true
            push!(history, :(if 0 <= $month < horizon + $(instance.tail) && $covered
                $call
            end))
        end
        flush = schedule.flush
        initialise = has_funds ? quote
            funds = UInt64(0)
            for j in 0:(subaccount_count(policy) - 1)
                key = subaccount_id(policy, j)
                0 <= key < 64 && (funds |= UInt64(1) << key)
            end
        end : nothing
    end
    return quote
        function compiled_project!(result, policy::NativeCells.LoopPolicy)
            horizon = proj_len(policy)
            0 <= horizon <= size(result, 1) || error("Invalid projection horizon $horizon")
            $initialise
            for tick in 0:(horizon + $flush - 1)
                $(history...)
                $(writes...)
            end
            return nothing
        end
    end
end
