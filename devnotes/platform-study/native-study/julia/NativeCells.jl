module NativeCells

export @cells, @devicecells, @staticdevicecells, @cell, modelround
modelround(x, n) = round(x; digits=n)

# Native code sees month and other cell arguments as Int. This compact record
# is also suitable for passing through a device-compatible array.
struct Key
    id::Int32
    a::Int32
    b::Int32
    c::Int32
end
Key(id::Integer, a::Integer=0, b::Integer=0, c::Integer=0) = Key(Int32(id), Int32(a), Int32(b), Int32(c))

mutable struct Recording
    order::Vector{Key}
    steps::Vector{Vector{Int32}}
    index::Dict{Key,Int32}
    stack::Vector{Vector{Int32}}
    outputs::Vector{Tuple{Int32,Int32}}
end
Recording() = Recording(Key[], Vector{Int32}[], Dict{Key,Int32}(), Vector{Int32}[], Tuple{Int32,Int32}[])

function observe!(recording, slot)
    if isempty(recording.stack)
        push!(recording.outputs, (length(recording.order), slot))
    else
        push!(recording.stack[end], slot)
    end
end

struct Read
    key::Key
    slot::Int32
end
struct Step
    key::Key
    slot::Int32
    first_read::Int32
    last_read::Int32
end
struct Output
    at::Int32
    slot::Int32
    month::Int32
    quantity::Int32
end
struct Plan
    steps::Vector{Step}
    reads::Vector{Read}
    outputs::Vector{Output}
    slots::Int
    horizon_step::Int
    horizon::Int
end

function finish(recording::Recording, horizon, quantities)
    length(recording.outputs) == 1 + horizon * quantities || error("Incomplete projection trace")
    n = length(recording.order)
    last_use = collect(1:n)
    for (i, deps) in enumerate(recording.steps), dep in deps
        last_use[dep] = i
    end
    for (i, dep) in recording.outputs
        last_use[dep] = max(last_use[dep], i)
    end
    expiry = [Int[] for _ in 1:n]
    for (dep, i) in enumerate(last_use)
        push!(expiry[i], dep)
    end
    slots = zeros(Int, n)
    free = Int[]
    reads = Read[]
    steps = Step[]
    count = 0
    for i in 1:n
        if isempty(free)
            count += 1
            slots[i] = count
        else
            slots[i] = pop!(free)
        end
        first = length(reads) + 1
        for dep in recording.steps[i]
            push!(reads, Read(recording.order[dep], slots[dep]))
        end
        push!(steps, Step(recording.order[i], slots[i], first, length(reads)))
        append!(free, (slots[j] for j in expiry[i]))
    end
    outputs = [Output(at, slots[dep], fld(i - 1, quantities), mod(i - 1, quantities) + 1)
               for (i, (at, dep)) in enumerate(@view recording.outputs[2:end])]
    return Plan(steps, reads, outputs, count, recording.outputs[1][2], horizon)
end

struct Replan <: Exception end

mutable struct Policy{D,A}
    data::D
    assumptions::A
    row::Int
    cache::Dict{Key,Float64}
    active::Set{Key}
    recording::Union{Nothing,Recording}
    plan::Union{Nothing,Plan}
    slots::Vector{Float64}
    read::Int
    last_read::Int
    dense_width::Int
    dense_values::Vector{Float64}
    dense_epochs::Vector{Int}
    generation::Int
end

function Policy(data, assumptions, row; months=0, cells=0)
    width = months > 0 ? months + 1 : 0
    return Policy(data, assumptions, row, Dict{Key,Float64}(), Set{Key}(), nothing, nothing,
                  Float64[], 0, 0, width, zeros(width * cells), zeros(Int, width * cells), 1)
end

function reset!(policy::Policy, row)
    policy.row = row
    policy.generation += 1
    if policy.generation == typemax(Int)
        fill!(policy.dense_epochs, 0)
        policy.generation = 1
    end
    empty!(policy.cache)
    empty!(policy.active)
    policy.recording = nothing
    policy.plan = nothing
end

@inline function readcell(body::F, policy::Policy, key::Key, args...) where F
    plan = policy.plan
    if plan !== nothing
        i = policy.read
        i <= policy.last_read || throw(Replan())
        read = @inbounds plan.reads[i]
        read.key == key || throw(Replan())
        policy.read = i + 1
        return @inbounds policy.slots[read.slot]
    end
    if key.b == 0 && key.c == 0 && 0 <= key.a < policy.dense_width
        slot = (Int(key.id) - 1) * policy.dense_width + Int(key.a) + 1
        return dense_value(body, policy, key, slot, args)
    end
    return evaluate_cell(body, policy, key, args)
end

@inline function dense_value(body::F, policy, key, slot, args) where F
    generation = policy.generation
    state = @inbounds policy.dense_epochs[slot]
    if state == generation
        policy.recording === nothing || observe!(policy.recording, policy.recording.index[key])
        return @inbounds policy.dense_values[slot]
    end
    return fill_dense!(body, policy, key, slot, generation, state, args)
end

@noinline function fill_dense!(body::F, policy, key, slot, generation, state, args) where F
    state == -generation && error("Cell dependency cycle at $key")
    recording = policy.recording
    recording === nothing || push!(recording.stack, Int32[])
    @inbounds policy.dense_epochs[slot] = -generation
    try
        result = Float64(body(policy, args...))
        @inbounds policy.dense_values[slot] = result
        @inbounds policy.dense_epochs[slot] = generation
        if recording !== nothing
            complete!(recording, key)
        end
        return result
    catch
        @inbounds policy.dense_epochs[slot] = 0
        rethrow()
    end
end

function complete!(recording, key)
    push!(recording.order, key)
    push!(recording.steps, pop!(recording.stack))
    index = Int32(length(recording.order))
    recording.index[key] = index
    observe!(recording, index)
end

@noinline function evaluate_cell(body::F, policy::Policy, key, args) where F
    recording = policy.recording
    value = get(policy.cache, key, nothing)
    if value !== nothing
        recording === nothing || observe!(recording, recording.index[key])
        return value
    end
    key in policy.active && error("Cell dependency cycle at $key")
    push!(policy.active, key)
    recording === nothing || push!(recording.stack, Int32[])
    try
        result = Float64(body(policy, args...))
        policy.cache[key] = result
        if recording !== nothing
            complete!(recording, key)
        end
        return result
    finally
        delete!(policy.active, key)
    end
end

function record!(policy, model, length_key, roots, months)
    recording = Recording()
    policy.recording = recording
    try
        horizon = Int(model.query(policy, length_key))
        0 <= horizon <= months || error("Invalid projection horizon $horizon")
        for t in 0:(horizon-1), root in roots
            model.query(policy, Key(root.id, t, root.b, root.c))
        end
        return finish(recording, horizon, length(roots))
    finally
        policy.recording = nothing
    end
end

function replay!(out, policy, dispatch, plan)
    length(policy.slots) >= plan.slots || resize!(policy.slots, plan.slots)
    policy.plan = plan
    terminal = 1
    try
        for i in eachindex(plan.steps)
            step = @inbounds plan.steps[i]
            policy.read, policy.last_read = step.first_read, step.last_read
            value = dispatch(policy, step.key)
            policy.read == policy.last_read + 1 || throw(Replan())
            if i == plan.horizon_step && value != plan.horizon
                throw(Replan())
            end
            @inbounds policy.slots[step.slot] = value
            while terminal <= length(plan.outputs) && plan.outputs[terminal].at == i
                result = @inbounds plan.outputs[terminal]
                @inbounds out[result.month + 1, result.quantity] = policy.slots[result.slot]
                terminal += 1
            end
        end
    finally
        policy.plan = nothing
    end
end

# The macro sees native Julia syntax and the data schema. It adds a policy
# argument, binds cell references, and retains argument/return declarations.
macro cell(_)
    error("@cell must be inside @cells")
end

struct Definition
    name::Symbol
    args::Vector{Symbol}
    result::Symbol
    body::Expr
end

function definitions(block)
    cells = Definition[]
    for node in block.args
        node isa LineNumberNode && continue
        node isa Expr && node.head == :macrocall && node.args[1] == Symbol("@cell") ||
            error("Expected an @cell function, got $node")
        fn = node.args[end]
        signature, result = fn.args[1].args
        name, args... = signature.args
        result in (:Float64, :Int, :Bool) || error("Specify a scalar return type for $name")
        all(a -> a isa Symbol, args) || error("Use integer cell keys for $name")
        push!(cells, Definition(name, collect(Symbol, args), result, fn.args[2]))
    end
    return cells
end

function bind(x, names, refs, locals)
    x isa Symbol && return x in locals ? x : x === :idx ? :(policy.row) :
        x === :data ? :(policy.data) : x in refs ? :(policy.assumptions.$x) : x
    x isa Expr || return x
    if x.head === :call && x.args[1] in names
        return Expr(:call, x.args[1], :policy, (bind(a, names, refs, locals) for a in x.args[2:end])...)
    end
    return Expr(x.head, (bind(a, names, refs, locals) for a in x.args)...)
end

function local_names!(locals, x)
    if x isa Expr
        if x.head in (:(=), :(+=), :(-=), :(*=), :(/=)) && x.args[1] isa Symbol
            push!(locals, x.args[1])
        end
        foreach(a -> local_names!(locals, a), x.args)
    end
    return locals
end

function body_method(cell, names, refs)
    locals = local_names!(Set(cell.args), cell.body)
    code = bind(cell.body, names, refs, locals)
    args = [:($a::Int) for a in cell.args]
    name = Symbol(:body_, cell.name)
    return quote
        @noinline function $name(policy::NativeCells.Policy, $(args...))::$(cell.result)
            $code
        end
    end
end

function build_dispatch(cells, mode)
    result = :(throw(ArgumentError("Unknown cell id $(key.id)")))
    keys = [:(Int(key.a)), :(Int(key.b)), :(Int(key.c))]
    for (id, cell) in reverse(collect(enumerate(cells)))
        name = mode === :dispatch ? Symbol(:body_, cell.name) : cell.name
        call = :($name(policy, $(keys[1:length(cell.args)]...)))
        result = :(if key.id == $id
            return Float64($call)
        else
            $result
        end)
    end
    return :(@noinline function $mode(policy, key::NativeCells.Key)::Float64
        $result
    end)
end

function dependencies(cell, names)
    edges = Tuple{Symbol,Symbol,String}[]
    function visit(node)
        node isa Expr || return
        if node.head === :call && node.args[1] in names
            name = node.args[1]
            args = node.args[2:end]
            relation = isempty(args) ? "invariant" : args[1] === :t ? "same month" :
                args[1] isa Expr && args[1].head == :call && args[1].args[1] in (:+, :-) &&
                args[1].args[2] === :t && args[1].args[end] isa Integer ?
                "offset $(args[1].args[1])$(args[1].args[end])" : "keyed or dynamic"
            push!(edges, (cell.name, name, relation))
        end
        foreach(visit, node.args)
    end
    visit(cell.body)
    return edges
end

include("NativeLoop.jl")

macro cells(block)
    start = time_ns()
    cells = definitions(block)
    names = Set(c.name for c in cells)
    refs = Set(fieldnames(getfield(__module__, :Refs)))
    edges = [edge for c in cells for edge in dependencies(c, names)]
    analysis_ns = time_ns() - start
    generation_start = time_ns()
    output = Expr(:block)
    for (id, c) in enumerate(cells)
        push!(output.args, body_method(c, names, refs))
        args = [:($a::Int) for a in c.args]
        key = :(NativeCells.Key($id, $(c.args...)))
        body = Symbol(:body_, c.name)
        push!(output.args, :(@inline $(c.name)(policy::NativeCells.Policy, $(args...)) =
            $(c.result)(NativeCells.readcell($body, policy, $key, $(c.args...)))))
    end
    direct_methods!(output, cells, names, refs)
    push!(output.args, build_dispatch(cells, :dispatch))
    push!(output.args, build_dispatch(cells, :query))
    push!(output.args, :(const CELL_IDS = Dict($( [:( $(String(c.name)) => $i ) for (i,c) in enumerate(cells)]... ))))
    push!(output.args, :(const NATIVE_DEPENDENCIES = Ref($(QuoteNode(edges)))))
    push!(output.args, :(const NATIVE_ANALYSIS_NS = $analysis_ns))
    push!(output.args, :(const NATIVE_GENERATION_NS = $(time_ns() - generation_start)))
    return esc(output)
end

# Device methods reuse the same native expressions. Error branches set a policy
# flag because exceptions and message construction are host facilities.
function device_expression(x, real, result)
    x isa Float64 && return real(x)
    x === :Float64 && return Symbol(real)
    x isa Expr || return x
    if x.head === :call && x.args[1] in (:throw, :error)
        return :(return NativeCells.reject!(policy, $result))
    elseif x.head === :call && x.args[1] === :modelround
        return Expr(:call, :(NativeCells.device_round), map(a -> device_expression(a, real, result), x.args[2:end])...)
    elseif x.head === :call && x.args[1] === :/ && length(x.args) == 3
        return Expr(:call, :(NativeCells.device_div), real, map(a -> device_expression(a, real, result), x.args[2:end])...)
    end
    return Expr(x.head, map(a -> device_expression(a, real, result), x.args)...)
end

@inline device_div(::Type{T}, a::Integer, b::Integer) where T = T(a) / T(b)
@inline device_div(::Type, a, b) = a / b

function device_round(x::T, digits) where {T<:AbstractFloat}
    factor = T(10) ^ digits
    return round(x * factor) / factor
end

struct DevicePolicy{D,A,R,M,V}
    data::D
    assumptions::A
    row::Int
    reads::R
    marks::M
    slots::V
    lane::Int
    base::Int
end

@inline function reject!(p::DevicePolicy, ::Type{T}) where T
    @inbounds p.marks[3, p.lane] = Int32(1)
    return zero(T)
end

@inline function readcell(_, p::DevicePolicy, key::Key, args...)
    read = @inbounds p.marks[1, p.lane]
    limit = @inbounds p.marks[2, p.lane]
    if read > limit
        return reject!(p, eltype(p.slots))
    end
    expected = @inbounds p.reads[read]
    expected.key == key || return reject!(p, eltype(p.slots))
    @inbounds p.marks[1, p.lane] = read + Int32(1)
    return @inbounds p.slots[p.base + expected.slot]
end

macro devicecells(block)
    cells = definitions(block)
    names = Set(c.name for c in cells)
    refs = Set(fieldnames(getfield(__module__, :Refs)))
    real = getfield(__module__, :DEVICE_REAL)
    output = Expr(:block)
    for (id, c) in enumerate(cells)
        result = c.result == :Float64 ? Symbol(real) : c.result
        locals = local_names!(Set(c.args), c.body)
        code = device_expression(bind(c.body, names, refs, locals), real, result)
        args = [:($a::Int) for a in c.args]
        key = :(NativeCells.Key($id, $(c.args...)))
        body = Symbol(:body_, c.name)
        push!(output.args, :(@noinline function $body(policy::NativeCells.DevicePolicy, $(args...))::$result
            $code
        end))
        push!(output.args, :(@inline $(c.name)(policy::NativeCells.DevicePolicy, $(args...)) =
            $result(NativeCells.readcell($body, policy, $key, $(c.args...)))))
    end
    # Keep the device result in the arithmetic precision through the cell switch.
    keys = [:(Int(key.a)), :(Int(key.b)), :(Int(key.c))]
    fallback = :(NativeCells.reject!(policy, $real))
    for (id, cell) in reverse(collect(enumerate(cells)))
        name = Symbol(:body_, cell.name)
        call = :($name(policy, $(keys[1:length(cell.args)]...)))
        fallback = :(if key.id == $id
            return $real($call)
        else
            $fallback
        end)
    end
    push!(output.args, :(@noinline function dispatch(policy, key::NativeCells.Key)::$real
        $fallback
    end))
    return esc(output)
end

include("StaticDevice.jl")

end
