struct DeviceHistory{T}
    value::T
    month::Int32
    epoch::Int32
    valid::Bool
end
Base.zero(::Type{DeviceHistory{T}}) where {T} = DeviceHistory(zero(T), Int32(0), Int32(0), false)

struct StaticDevicePolicy{D,A,F,I,B,M}
    data::D
    assumptions::A
    row::Int
    real::F
    integer::I
    boolean::B
    errors::M
    lane::Int
    epoch::Int32
end

@inline function reject!(p::StaticDevicePolicy, ::Type{T}) where T
    @inbounds p.errors[p.lane] = Int32(1)
    return zero(T)
end

function scheduled_host_expression(x, result)
    x isa Expr || return x
    if x.head === :call && x.args[1] in (:throw, :error)
        return :(return NativeCells.reject!(policy, $result))
    end
    return Expr(x.head, (scheduled_host_expression(a, result) for a in x.args)...)
end

macro staticdevicecells(block)
    cells = definitions(block)
    names = Set(c.name for c in cells)
    refs = Set(fieldnames(getfield(__module__, :Refs)))
    real = getfield(__module__, :DEVICE_REAL)
    host = isdefined(__module__, :DEVICE_HOST)
    output = Expr(:block)
    for c in cells
        result = c.result == :Float64 ? Symbol(real) : c.result
        locals = local_names!(Set(c.args), c.body)
        native = bind(c.body, names, refs, locals)
        code = host ? scheduled_host_expression(native, result) : device_expression(native, real, result)
        args = [:($a::Int) for a in c.args]
        body = Symbol(:body_, c.name)
        method = :(function $body(policy::NativeCells.StaticDevicePolicy, $(args...))::$result
            $code
        end)
        push!(output.args, host ? method : :(@noinline $method))
    end
    host && push!(output.args, :(const FAST_CELL_DEFINITIONS = $(QuoteNode(cells))))
    return esc(output)
end

function acyclic_cell_names(cpu)
    graph = Dict(name=>Symbol[] for (name, _, _) in cpu.LOOP_SIGNATURES)
    for (caller, callee, _) in cpu.NATIVE_DEPENDENCIES[]
        push!(graph[caller], callee)
    end
    function acyclic(name, active, done)
        name in done && return true
        name in active && return false
        push!(active, name)
        all(callee -> acyclic(callee, active, done), graph[name]) || return false
        delete!(active, name)
        push!(done, name)
        return true
    end
    return Set(name for name in keys(graph) if acyclic(name, Set{Symbol}(), Set{Symbol}()))
end

function tight_reads(body, cell, keys, step, index, cpu, order, positions, layout, slots)
    values = Dict(zip(cell.args[2:end], keys))
    count = 0
    function rewrite(node)
        node isa Expr || return node
        if node.head === :call && length(node.args) >= 2 && node.args[1] isa Symbol && node.args[2] === :t
            id = get(cpu.CELL_IDS, string(node.args[1]), 0)
            extra = [a isa Int ? a : get(values, a, nothing) for a in node.args[3:end]]
            if id != 0 && all(a -> a isa Int, extra)
                key = Key(id, 0, extra...)
                earlier = get(positions, key, index)
                if earlier < index && order[earlier].delay == step.delay && order[earlier].tail >= step.tail
                    bank, offset, size, _ = layout[key]
                    access = slots(bank, :($offset + (t & $(size-1))))
                    stored = gensym(:stored)
                    count += 1
                    return :(let $stored = $access
                        $stored.epoch == policy.epoch && $stored.valid ? $stored.value : $node
                    end)
                end
            end
        end
        return Expr(node.head, map(rewrite, node.args)...)
    end
    result = rewrite(body)
    return result, count
end

function device_month_program(cpu, inputs, schedule, real; host_module=nothing)
    host = host_module !== nothing
    layout = Dict{Key,Tuple{Symbol,Int,Int,DataType}}()
    offsets = Dict(:real=>0, :integer=>0, :boolean=>0)
    bank_info(result) = result === :Int ? (:integer, Int) : result === :Bool ? (:boolean, Bool) : (:real, real)
    lane = host ? 1 : :(policy.lane)
    slots(bank, index) = :(@inbounds getindex(policy.$bank, $index, $lane))
    error_slot = :(policy.errors[$lane])
    for step in schedule.order
        _, _, result = cpu.LOOP_SIGNATURES[step.key.id]
        field, type = bank_info(result)
        size = nextpow(2, step.depth + 1)
        layout[step.key] = (field, offsets[field] + 1, size, type)
        offsets[field] += size
    end
    pure = acyclic_cell_names(cpu)
    code = Expr(:block)
    for (id, (name, keys, result)) in enumerate(cpu.LOOP_SIGNATURES)
        args = [:($a::Int) for a in keys]
        body = Symbol(:body_, name)
        body_call = :($body(policy, $(keys...)))
        bank, type = bank_info(result)
        contents = Expr(:block)
        if isempty(keys)
            offset = offsets[bank] + 1
            offsets[bank] += 1
            value = slots(bank, offset)
            push!(contents.args, quote
                stored = $value
                stored.epoch == policy.epoch && stored.valid && return stored.value
                prior = @inbounds $error_slot
                @inbounds $error_slot = Int32(0)
                calculated = $body_call
                failed = @inbounds $error_slot
                if iszero(failed)
                    @inbounds policy.$bank[$offset, $lane] = NativeCells.DeviceHistory(calculated, Int32(0), policy.epoch, true)
                end
                @inbounds $error_slot = failed | prior
                return calculated
            end)
        else
            if first(keys) === :t
                for step in schedule.order
                    step.key.id == id || continue
                    _, offset, size, _ = layout[step.key]
                    selectors = [:( $key == $value ) for (key,value) in zip(keys[2:end], (step.key.b, step.key.c))]
                    matches = isempty(selectors) ? true : reduce((a,b) -> :($a && $b), selectors)
                    value = slots(bank, :($offset + (t & $(size-1))))
                    push!(contents.args, :(if $matches
                        stored = $value
                        if stored.epoch == policy.epoch && stored.month == t && stored.valid
                            return stored.value
                        end
                    end))
                end
            end
            can_call = first(keys) !== :t || name in pure
            push!(contents.args, :(return $(can_call ? body_call : :(NativeCells.reject!(policy, $type)))))
        end
        push!(code.args, :(@inline function $name(policy::NativeCells.StaticDevicePolicy, $(args...))::$type
            $contents
        end))
    end
    steps = Expr(:block)
    positions = Dict(step.key=>i for (i,step) in enumerate(schedule.order))
    for (index, step) in enumerate(schedule.order)
        name, args, _ = cpu.LOOP_SIGNATURES[step.key.id]
        body = Symbol(:body_, name)
        bank, offset, size, _ = layout[step.key]
        where = :($offset + (month & $(size-1)))
        keys = Int.((step.key.b,step.key.c)[1:(length(args)-1)])
        covered = host && length(args) > 1 && args[2] === :i && haskey(cpu.CELL_IDS, "subaccount_id") && 0 <= step.key.b < 64 ?
            :(funds & $(UInt64(1) << step.key.b) != 0) : true
        if host
            native = host_module.FAST_CELL_DEFINITIONS[step.key.id]
            rewrite, count = tight_reads(native.body, native, keys, step, index, cpu, schedule.order, positions, layout, slots)
            if count > 0
                names = Set(first(signature) for signature in cpu.LOOP_SIGNATURES)
                refs = Set(fieldnames(cpu.Refs))
                localvars = local_names!(Set(native.args), rewrite)
                bound = scheduled_host_expression(bind(rewrite, names, refs, localvars), native.result)
                body = Symbol(:fast_step_, index)
                push!(code.args, :(function $body(policy::NativeCells.StaticDevicePolicy, $([:($a::Int) for a in native.args]...))::$(native.result)
                    $bound
                end))
            end
        end
        push!(steps.args, quote
            month = tick - $(step.delay)
            if 0 <= month < horizon + $(step.tail) && $covered
                @inbounds $error_slot = Int32(0)
                value = $body(policy, month, $(keys...))
                valid = iszero(@inbounds $error_slot)
                @inbounds policy.$bank[$where, $lane] = NativeCells.DeviceHistory(value, Int32(month), policy.epoch, valid)
            end
        end)
    end
    spec = inputs.metadata
    calls = get(spec, "calls", Dict())
    for (q, quantity) in enumerate(spec["quantities"])
        name, extra... = get(calls, quantity, [quantity])
        keys = [a isa Int ? a : inputs.assumptions[a] for a in extra]
        delay = schedule.delays[Key(cpu.CELL_IDS[name], 0, keys...)]
        output = host ? :(@inbounds series[month + 1, $q] = accumulate ? series[month + 1, $q] + value : value) :
            :(@inbounds series[month + 1, $q, policy.lane] = value)
        push!(steps.args, quote
            month = tick - $delay
            if 0 <= month < horizon
                @inbounds $error_slot = Int32(0)
                value = Float64($(Symbol(name))(policy, month, $(keys...)))
                if !iszero(@inbounds $error_slot) || !isfinite(value)
                    return Int32(1 + month + ($q - 1) * size(series,1))
                end
                $output
            end
        end)
    end
    initialise = host && haskey(cpu.CELL_IDS, "subaccount_id") ? quote
        funds = UInt64(0)
        for j in 0:(subaccount_count(policy) - 1)
            key = subaccount_id(policy, j)
            0 <= key < 64 && (funds |= UInt64(1) << key)
        end
    end : nothing
    signature = host ? :(static_project(policy, series, ::Val{accumulate}) where {accumulate}) : :(static_project(policy, series))
    push!(code.args, Expr(:function, signature, quote
            @inbounds $error_slot = Int32(0)
            horizon = proj_len(policy)
            if !iszero(@inbounds $error_slot) || !(0 <= horizon <= size(series,1))
                return Int32(-1)
            end
            $initialise
            for tick in 0:(horizon + $(schedule.flush) - 1)
                $steps
            end
            return Int32(0)
    end))
    return code, (offsets[:real], offsets[:integer], offsets[:boolean])
end
