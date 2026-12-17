# The scheduled projection has no policy memoization methods. Each worker
# reuses typed circular storage sized from the last read at an execution tick.
struct Instance
    name::Symbol
    keys::Tuple
end

const RelativeEdge = Tuple{Instance,Int,Int}
const Slot = NamedTuple{(:field,:offset,:length),Tuple{Symbol,Int,Int}}

struct ScheduleError <: Exception
    location::LineNumberNode
    cell::Symbol
    detail::String
end

function Base.showerror(io::IO, err::ScheduleError)
    print(io, err.location.file, ':', err.location.line, ": Cell ", err.cell, ": ", err.detail)
end

struct StepBank{T}
    values::Vector{T}
    months::Vector{Int}
    epochs::Vector{Int32}
    failures::Dict{Int,Exception}
end

StepBank(::Type{T}, n) where T =
    StepBank(Vector{T}(undef, n), zeros(Int, n), zeros(Int32, n), Dict{Int,Exception}())

mutable struct ScheduledPolicy{D,A}
    data::D
    assumptions::A
    row::Int
    epoch::Int32
    reals::StepBank{Float64}
    integers::StepBank{Int}
    booleans::StepBank{Bool}
end

function ScheduledPolicy(data, assumptions, counts)
    return ScheduledPolicy(data, assumptions, 0, Int32(1),
                           StepBank(Float64, counts[:reals]), StepBank(Int, counts[:integers]),
                           StepBank(Bool, counts[:booleans]))
end

function reset_schedule!(p::ScheduledPolicy, row)
    p.row = row
    if p.epoch == typemax(Int32)
        foreach(bank -> fill!(bank.epochs, 0), (p.reals, p.integers, p.booleans))
        p.epoch = Int32(1)
    else
        p.epoch += Int32(1)
    end
    foreach(bank -> empty!(bank.failures), (p.reals, p.integers, p.booleans))
    return nothing
end

@inline function read_step(bank::StepBank{T}, slot, month, epoch, cell) where T
    @inbounds begin
        bank.months[slot] == month || error("unscheduled month $month in $cell")
        state = bank.epochs[slot]
        state == epoch && return bank.values[slot]
        state == -epoch && throw(bank.failures[slot])
    end
    error("uninitialized month $month in $cell")
end

@inline function write_step!(f::F, p, bank, slot, month) where F
    try
        @inbounds bank.values[slot] = f(p, month)
        @inbounds bank.epochs[slot] = p.epoch
    catch err
        err isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
        bank.failures[slot] = err
        @inbounds bank.epochs[slot] = -p.epoch
    end
    @inbounds bank.months[slot] = month
    return nothing
end

function copy_step!(bank, source, target)
    @inbounds begin
        bank.months[target] = bank.months[source]
        bank.epochs[target] = bank.epochs[source]
        if bank.epochs[source] < 0
            bank.failures[target] = bank.failures[source]
        else
            bank.values[target] = bank.values[source]
        end
    end
    return nothing
end

is_timed(c::NativeCells.Cell) = !isempty(c.keys) && first(c.keys) === :t

# Evaluate only syntax whose result follows from a known key, an Int reference
# fixed by the plan or a literal. Financial arithmetic stays in Julia.
function literal(node, constants)
    node isa Union{Int,Bool} && return node
    if node isa Symbol
        value = get(constants, node, nothing)
        return value isa Union{Int,Bool} ? value : value isa ClockBound && exact(value) ?
            numerator(value.low) : nothing
    end
    if node isa Expr && node.head === :block
        statements = filter(x -> !(x isa LineNumberNode), node.args)
        return length(statements) == 1 ? literal(only(statements), constants) : nothing
    end
    node isa Expr && node.head in (:call, :&&, :||) || return nothing
    op, args = node.head === :call ? (node.args[1], node.args[2:end]) : (node.head, node.args)
    op isa Symbol || return nothing
    if op in (:&&, :||)
        lhs = literal(args[1], constants)
        lhs isa Bool || return nothing
        return (op === :&& && !lhs) || (op === :|| && lhs) ? lhs : literal(args[2], constants)
    end
    op in (:(==), :(!=), :<, :<=, :>, :>=, :!, :iszero, :+, :-, :*) || return nothing
    values = map(arg -> literal(arg, constants), args)
    any(isnothing, values) && return nothing
    return getfield(Base, op)(values...)
end

function affine_offset(node, base, constants)
    node === base && return 0
    node isa Expr && node.head === :call && length(node.args) == 3 || return nothing
    op, left, right = node.args
    op in (:+, :-) || return nothing
    offset = affine_offset(left, base, constants)
    value = literal(right, constants)
    offset isa Int && value isa Int || return nothing
    return op === :+ ? offset + value : offset - value
end

function terminates(node)
    node isa Expr || return false
    return node.head === :return ||
           (node.head === :block && any(terminates, node.args)) ||
           (node.head === :if && length(node.args) == 3 && all(terminates, node.args[2:end]))
end

# Keep source order, short circuits and branch scopes. Constant branch
# selection is used for enum-key instances before looking for dependencies.
function reduce_branches(node, constants)
    node isa Expr || return node
    head = node.head === :elseif ? :if : node.head
    if head in (:if, :&&, :||)
        decision = literal(first(node.args), constants)
        if decision isa Bool
            if head === :if
                chosen = decision ? node.args[2] : get(node.args, 3, nothing)
                return reduce_branches(chosen, constants)
            end
            return decision == (node.head === :&&) ?
                reduce_branches(node.args[2], constants) : decision
        end
    elseif node.head === :block
        body = Expr(:block)
        for child in node.args
            reduced = reduce_branches(child, constants)
            push!(body.args, reduced)
            terminates(reduced) && break
        end
        return body
    end
    return Expr(head, (reduce_branches(child, constants) for child in node.args)...)
end

# Prove a finite selector domain only for lookup(j) over the complete
# zero-based policy range. These markers are never numeric bounds.
struct PositionRange
    count::Symbol
end
struct SelectedKey
    count::Symbol
    lookup::Symbol
end

function position_range(range)
    Meta.isexpr(range, :call, 3) && range.args[1] === :(:) && range.args[2] === 0 || return nothing
    hi = range.args[3]
    Meta.isexpr(hi, :call, 3) && hi.args[1] === :- && hi.args[3] === 1 || return nothing
    n = hi.args[2]
    Meta.isexpr(n, :call, 1) && first(n.args) isa Symbol || return nothing
    PositionRange(first(n.args))
end

function selected_key(expr, env)
    if expr isa Symbol
        value = get(env, expr, nothing)
        return value isa SelectedKey ? value : nothing
    end
    Meta.isexpr(expr, :call, 2) && first(expr.args) isa Symbol || return nothing
    index = get(env, expr.args[2], nothing)
    index isa PositionRange ? SelectedKey(index.count, first(expr.args)) : nothing
end

function emit_step_body(c, body, constants, references, on_call; definitions=nothing)
    locals = NativeCells.local_names!(Set(c.keys), body)
    function rewrite(node, current)
        if node isa Symbol
            return node in locals ? node : node === :idx ? :(p.row) :
                node === :data ? :(p.data) : node in references ? :(p.assumptions.$node) : node
        end
        node isa Expr || return node
        node.head in (:quote, :inert) && return node
        recurse(child) = rewrite(child, current)
        if node.head === :call && node.args[1] isa Symbol
            args = node.args[2:end]
            replacement = on_call(node.args[1], args, recurse, current)
            replacement === nothing || return replacement
        elseif definitions !== nothing
            if node.head === :block
                emitted = Expr(:block)
                for stmt in node.args
                    push!(emitted.args, recurse(stmt))
                    if Meta.isexpr(stmt,:if) && terminates(stmt.args[2]) &&
                            Meta.isexpr(stmt.args[1],:||)
                        current[Symbol("#guarded_continuation")] = true
                    end
                end
                return emitted
            elseif node.head === :(=) && node.args[1] isa Symbol
                lhs, rhs = node.args
                bound = clock_bound(rhs, current, definitions)
                expression = recurse(rhs)
                current[lhs] = isnothing(bound) ? selected_key(rhs, current) : bound
                return Expr(:(=), lhs, expression)
            elseif node.head in (:(+=), :(-=), :(*=), :(/=)) && node.args[1] isa Symbol
                expression = Expr(node.head, map(recurse, node.args)...)
                current[node.args[1]] = nothing
                return expression
            elseif node.head === :for && Meta.isexpr(node.args[1], :(=)) && node.args[1].args[1] isa Symbol
                binding, block = node.args
                index, range = binding.args
                iter = recurse(range)
                inner = copy(current)
                for name in NativeCells.local_names!(Set{Symbol}(), block)
                    inner[name] = current[name] = nothing
                end
                inner[index] = induction_bound(range, current, definitions)
                if isnothing(inner[index]) && index ∉ NativeCells.local_names!(Set{Symbol}(), block)
                    inner[index] = position_range(range)
                end
                return Expr(:for, Expr(:(=), index, iter), rewrite(block, inner))
            elseif node.head in (:if, :&&, :||, :for, :while, :let)
                # A branch may establish local bounds, but they cannot flow
                # outside a conditional if they hold on only one path.
                child_env = copy(current)
                args = map(child -> rewrite(child, copy(child_env)), node.args)
                for name in NativeCells.local_names!(Set{Symbol}(), node)
                    current[name] = nothing
                end
                return Expr(node.head, args...)
            end
        end
        return Expr(node.head, map(recurse, node.args)...)
    end
    return rewrite(body, constants)
end

function temporal_schedule(graph, roots)
    delays = Dict(node => 0 for node in keys(graph))
    for pass in 1:(length(graph) + 1)
        changed = false
        for (consumer, dependencies) in graph, (producer, _, high) in dependencies
            proposed = delays[producer] + high
            if proposed > delays[consumer]
                delays[consumer] = proposed
                changed = true
            end
        end
        changed || break
        pass > length(graph) && error("infeasible future dependency cycle")
    end
    tail = Dict(node => (node in roots ? 0 : typemin(Int) ÷ 2) for node in keys(graph))
    for _ in 1:length(graph)
        changed = false
        for (consumer, dependencies) in graph, (producer, _, high) in dependencies
            proposed = tail[consumer] + high
            if proposed > tail[producer]
                tail[producer] = proposed
                changed = true
            end
        end
        changed || break
    end
    # Retain all in-horizon states even when the last use is earlier.
    tail = Dict(node => max(0, end_offset) for (node,end_offset) in tail)
    depth = Dict(node => 0 for node in keys(graph))
    before = Dict(node => Instance[] for node in keys(graph))
    for (consumer, dependencies) in graph, (producer, low, high) in dependencies
        earliest = delays[consumer] - delays[producer] - high
        latest = delays[consumer] - delays[producer] - low
        earliest >= 0 || error("inconsistent time proof")
        depth[producer] = max(depth[producer], latest)
        iszero(earliest) && push!(before[consumer], producer)
    end
    ordered = Instance[]
    active = Set{Instance}()
    ready = Set{Instance}()
    function visit(node)
        node in ready && return
        node in active && error("same-tick Cell cycle at $node")
        push!(active, node)
        foreach(visit, before[node])
        delete!(active, node)
        push!(ready, node)
        push!(ordered, node)
    end
    foreach(visit, sort!(collect(keys(graph)); by=node -> (node.name, node.keys)))
    return (; ordered, delays, tail, depth)
end

function slot_index(slot, month)
    return :($(slot.offset) + ($month & $(slot.length - 1)))
end

# Recompute the mask for each policy, including when a loaded worker
# changes books. If a speculative lookup fails, keep the full schedule.
# The original selector and its errors remain at the actual read site.
function compact_mask(p, count::F, lookup::G) where {F,G}
    try
        n = count(p)
        0 <= n <= NativeCells.COMPACT_KEY_COUNT || return typemax(UInt64)
        bits = zero(UInt64)
        for j in 0:(n - 1)
            key = lookup(p, j)
            0 <= key < NativeCells.COMPACT_KEY_COUNT || return typemax(UInt64)
            bits |= UInt64(1) << key
        end
        return bits
    catch err
        err isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
        return typemax(UInt64)
    end
end

# Seed roots and absolute reads unconditionally. Each selector contributes
# a union of possible keys. Propagate it through ordinary reads (including
# delayed recurrences) until stable. No condition may suppress a direct read.
function key_guards(roots, anchored, fixed, selected, leaf)
    live = Set{Instance}()
    needed = Dict{Instance,Dict{SelectedKey,UInt64}}()
    function mark(node, domain, bits)
        node in live && return
        if isnothing(domain)
            push!(live, node)
        else
            uses = get!(needed, node, Dict{SelectedKey,UInt64}())
            prior = get(uses, domain, zero(UInt64))
            prior & bits == bits && return
            uses[domain] = prior | bits
        end
        for target in fixed[node]
            mark(target, domain, bits)
        end
    end
    for node in roots
        mark(node, nothing, nothing)
    end
    for (node, _) in keys(anchored)
        mark(node, nothing, nothing)
    end
    for (node, domain, key) in selected
        mark(node, domain, UInt64(1) << key)
    end
    masks = Dict{SelectedKey,Symbol}()
    init = Expr[]
    guards = Dict{Instance,Expr}()
    for node in sort!(collect(keys(needed)); by=n -> (n.name, n.keys))
        node in live && continue
        tests = Expr[]
        for domain in sort!(collect(keys(needed[node])); by=d -> (d.count, d.lookup))
            mask = get!(masks, domain) do
                name = Symbol(:active_keys_, length(masks) + 1)
                push!(init, :($name = compact_mask(p, $(leaf(domain.count)), $(leaf(domain.lookup)))))
                name
            end
            bits = needed[node][domain]
            push!(tests, :(($mask & $bits) != 0))
        end
        guards[node] = reduce((a,b) -> :($a || $b), tests)
    end
    return init, guards
end

function scheduled_report(m, continuous, discrete, data, assumptions, months)
    defs = copy(m.DEFINITIONS)
    names = [h.args[1].args[1].args[1] for h in m.EDIT_HELPERS]
    edited_helpers = Set{Symbol}(names)
    # A unique typed monthly helper participates in the same graph as a
    # monthly Cell, including speculative error handling and lazy reads.
    for (name, method) in zip(names, m.EDIT_HELPERS)
        count(==(name),names) == 1 || continue
        signature, result = method.args[1].args
        signature.args[2:end] == [:(t::Int)] && result in NativeCells.SCALARS || continue
        defs[name] = NativeCells.cell_def(method,method.args[2].args[1])
        delete!(edited_helpers,name)
    end
    refs = Set(fieldnames(typeof(assumptions)))
    all_refs = Dict(name => getproperty(assumptions, name) for name in refs
                    if getproperty(assumptions, name) isa Union{Int,Bool})
    graph = Dict{Instance,Vector{RelativeEdge}}()
    fixed_reads = Dict{Instance,Set{Instance}}()
    selected_reads = Tuple{Instance,SelectedKey,Int}[]
    leaves = Dict{Symbol,Expr}()
    active = Set{Symbol}()
    native_helpers = Set{Symbol}()
    active_helpers = Set{Symbol}()
    purity = Dict{Symbol,Bool}()
    pure_active = Set{Symbol}()
    slots = Dict{Instance,Slot}()
    anchored = Dict{Tuple{Instance,Int},Slot}()
    code = Expr(:block)
    leaf_name(name) = Symbol(:scheduled_leaf_, name)
    function anchor_expression(c)
        isempty(c.keys) || return nothing
        statements = filter(x -> !(x isa LineNumberNode), c.body.args)
        length(statements) == 1 || return nothing
        only_statement = only(statements)
        only_statement isa Expr && only_statement.head === :return || return nothing
        expression = only(only_statement.args)
        expression isa Expr && expression.head === :call || return nothing
        target = get(defs, expression.args[1], nothing)
        target === nothing || is_timed(target) || return nothing
        return target === nothing ? nothing : expression
    end

    function fail(cell, message)
        throw(ScheduleError(cell.location, cell.name, message))
    end

    function helper(name)
        name in native_helpers && return name
        name in active_helpers && error("cycle in typed helper $name")
        push!(active_helpers, name)
        for method in m.EDIT_HELPERS
            signature, result = method.args[1].args
            selected, args... = signature.args
            selected == name || continue
            keys = Symbol[a isa Symbol ? a : a.args[1] for a in args]
            def = NativeCells.Cell(name, keys, result, method.args[2], method.args[2].args[1])
            function replace_call(callee, params, rewrite, _)
                haskey(defs, callee) && fail(def, "$name requires scheduled analysis of Cell $callee")
                callee in edited_helpers || return nothing
                return Expr(:call, helper(callee), :p, map(rewrite, params)...)
            end
            bound = emit_step_body(def, def.body, all_refs, refs, replace_call)
            push!(code.args, :(function $name(p::ScheduledPolicy, $(args...))::$result
                $bound
            end))
        end
        push!(native_helpers, name)
        delete!(active_helpers, name)
        return name
    end

    function pure(name)
        haskey(purity, name) && return purity[name]
        name in pure_active && return false
        push!(pure_active, name)
        function scan(x)
            x isa Expr || return true
            if x.head === :call
                callee = first(x.args)
                callee in edited_helpers && return false
                haskey(defs, callee) && !pure(callee) && return false
            end
            return all(scan, x.args)
        end
        answer = scan(defs[name].body)
        delete!(pure_active, name)
        purity[name] = answer
        return answer
    end

    # A single descending integer recurrence over otherwise stateless
    # inputs can be unfolded in increasing order. Preserve a speculative
    # error only if the next iteration actually reads its predecessor.
    ordinals = Dict{Symbol,Symbol}()
    function ordinal(c)
        haskey(ordinals, c.name) && return ordinals[c.name]
        length(c.keys) == 1 || return nothing
        key = only(c.keys)
        start = recurrence_start(c.body, key, c.name, terminates)
        isnothing(start) && return nothing
        function eligible(x)
            x isa Expr || return true
            if x.head === :call
                op = first(x.args)
                op in edited_helpers && return false
                if op === c.name
                    return length(x.args)==2 && affine_offset(x.args[2],key,all_refs) == -1
                end
                haskey(defs,op) && !pure(op) && return false
            end
            return all(eligible,x.args)
        end
        eligible(c.body) || return nothing
        prior, problem = gensym(:prior), gensym(:problem)
        function replace_call(op, args, rewrite, _)
            op === c.name && return :(isnothing($problem) ? $prior : throw($problem))
            haskey(defs,op) || return nothing
            return Expr(:call, leaf(op), :p, map(rewrite,args)...)
        end
        expression = emit_step_body(c,c.body,all_refs,refs,replace_call)
        step = Symbol(:transition_,c.name)
        method = Symbol(:ordered_,c.name)
        push!(code.args, quote
            function $step(p::ScheduledPolicy, $key::Int, $prior, $problem)::$(c.result)
                $expression
            end
            function $method(p::ScheduledPolicy, stop::Int)::$(c.result)
                value = zero($(c.result))
                failure = nothing
                for index in min($start,stop):stop
                    try
                        value = $step(p,index,value,failure)
                        failure = nothing
                    catch err
                        err isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
                        failure = err
                    end
                end
                isnothing(failure) || throw(failure)
                return value
            end
        end)
        ordinals[c.name] = method
    end

    function leaf(name)
        haskey(leaves, name) && return leaf_name(name)
        def = defs[name]
        name in active && fail(def, "non-month Cell recurrence requires a separate finite phase")
        push!(active, name)
        function replace_call(callee, args, rewrite, _)
            callee in edited_helpers && return Expr(:call, helper(callee), :p, map(rewrite, args)...)
            haskey(defs, callee) || return nothing
            is_timed(defs[callee]) && !pure(callee) &&
                fail(def, "$callee reads a dynamic month from a non-month key")
            return Expr(:call, leaf(callee), :p, map(rewrite, args)...)
        end
        bound = emit_step_body(def, def.body, all_refs, refs, replace_call)
        args = [:($arg::Int) for arg in def.keys]
        method = leaf_name(name)
        leaves[name] = :(function $method(p::ScheduledPolicy, $(args...))::$(def.result)
            $bound
        end)
        push!(code.args, leaves[name])
        delete!(active, name)
        return method
    end

    function body(node, visiting)
        def = defs[node.name]
        constants = Dict{Symbol,Any}(all_refs)
        for key in NativeCells.local_names!(Set(def.keys), def.body)
            delete!(constants, key)
        end
        for (key, value) in zip(def.keys[2:end], node.keys)
            constants[key] = value
        end
        constants[first(def.keys)] = ClockBound(:logical_month)
        helper_count = Ref(0)
        nonmonth_stack = Set{Symbol}()
        function lower(declaration, environment)
            reduced = reduce_branches(declaration.body, environment)
            return emit_step_body(declaration, reduced, environment, refs, replace_call;
                                  definitions=defs)
        end
        function replace_call(callee, args, rewrite, environment, selection=nothing)
            callee in edited_helpers && return Expr(:call, helper(callee), :p, map(rewrite, args)...)
            haskey(defs, callee) || return nothing
            consumer = defs[callee]
            # A bounded scan may be consumed under a guard that makes all
            # its selected months historical. Schedule that use separately
            # and check the bound at every actual read, including the tail.
            scan = args == [:t] && consumer.keys == [:t] &&
                   any(x -> Meta.isexpr(x, :for), consumer.body.args)
            guarded = scan && isempty(nonmonth_stack) &&
                      get(environment, Symbol("#guarded_continuation"), false) === true
            if !is_timed(consumer) || guarded
                anchor = anchor_expression(consumer)
                if anchor !== nothing
                    name, clock, non_time... = anchor.args
                    month = literal(clock, all_refs)
                    keys = map(key -> literal(key, all_refs), non_time)
                    month isa Int && 0 <= month <= months && all(key -> key isa Int, keys) ||
                        fail(def, "$callee has an unsupported absolute month or key")
                    target = Instance(name, Tuple(keys))
                    if visiting
                        anchored[(target, month)] = (field=:unused, offset=0, length=1)
                        visit(target)
                        return :(nothing)
                    end
                    slot = anchored[(target, month)]
                    return :(read_step(p.$(slot.field), $(slot.offset), $month, p.epoch, $(QuoteNode(name))))
                end
                pure(callee) && return Expr(:call, leaf(callee), :p, map(rewrite, args)...)
                ordered = ordinal(consumer)
                isnothing(ordered) || return Expr(:call, ordered, :p, map(rewrite, args)...)
                # A non-month helper can refer back to the caller's clock
                # through a statically bounded argument, e.g. a policy year.
                callee in nonmonth_stack && fail(consumer, "non-month Cell recurrence requires a separate finite phase")
                push!(nonmonth_stack, callee)
                bound_args = map(arg -> clock_bound(arg, environment, defs), args)
                helper_env = Dict{Symbol,Any}(all_refs)
                for key in NativeCells.local_names!(Set(consumer.keys), consumer.body)
                    delete!(helper_env, key)
                end
                merge!(helper_env, Dict(zip(consumer.keys, bound_args)))
                guarded && (helper_env[Symbol("#history_only")] = true)
                helper_body = lower(consumer, helper_env)
                delete!(nonmonth_stack, callee)
                emitted_args = map(rewrite, args)
                visiting && return :(nothing)
                helper_count[] += 1
                helper_name = Symbol(:scheduled_keyfn_, node.name, :_, join(node.keys, "_"), :_, helper_count[])
                parameters = [:($key::Int) for key in consumer.keys]
                push!(code.args, :(function $helper_name(p::ScheduledPolicy, $(parameters...))::$(consumer.result)
                    $helper_body
                end))
                return Expr(:call, helper_name, :p, emitted_args...)
            end
            offsets = offsets_for(first(args), environment, defs)
            keys = map(a -> literal(a, environment), args[2:end])
            fixed_keys = all(key -> key isa Int, keys)
            if (isnothing(offsets) || !fixed_keys) && pure(callee)
                return Expr(:call, leaf(callee), :p, map(rewrite, args)...)
            end
            # For a policy-invariant index, retain the whole past and check
            # the selected month at the exact point of the original read.
            historical = get(environment, Symbol("#history_only"), false) === true &&
                         !isnothing(offsets) && offsets[2] > 0
            checked = isnothing(offsets)
            if checked
                index = first(args)
                Meta.isexpr(index, :call, 1) && haskey(defs, index.args[1]) &&
                    pure(index.args[1]) && defs[index.args[1]].result === :Int ||
                    fail(def, "$callee has an unsupported dynamic month: $index")
                offsets = (-months, 0)
            end
            if historical
                offsets = (min(0,offsets[1]),0)
                checked = true
            end
            if !fixed_keys
                # Expand one dynamic compact index into ordinary instance
                # edges. Only the chosen read observes deferred errors.
                count(isnothing, keys) == 1 || fail(def, "$callee requires multiple dynamic keys")
                index = findfirst(isnothing, keys) + 1
                selector = rewrite(args[index])
                domain = selected_key(args[index], environment)
                if !isnothing(domain)
                    # Only use policy-invariant typed Cells. Unknown helpers,
                    # mutable clocks and unconstrained selectors stay checked.
                    valid(name, arity) = haskey(defs, name) && length(defs[name].keys) == arity &&
                        defs[name].result === :Int && !is_timed(defs[name]) && pure(name)
                    if !valid(domain.count, 0) || !valid(domain.lookup, 1) || NativeCells.COMPACT_KEY_COUNT > 64
                        domain = nothing
                    end
                end
                key = gensym(:key)
                choice = :(throw(BoundsError()))
                for k in 0:(NativeCells.COMPACT_KEY_COUNT - 1)
                    fixed = Any[args...]
                    fixed[index] = k
                    condition = isnothing(domain) ? nothing : (domain, k)
                    value = replace_call(callee, fixed, rewrite, environment, condition)
                    visiting || (choice = :($key === $k ? $value : $choice))
                end
                visiting && return :(nothing)
                return :(let $key = $selector; $choice; end)
            end
            target = Instance(callee, Tuple(keys))
            # Month expressions can themselves read scheduled Cells.
            visiting && rewrite(first(args))
            if visiting
                push!(graph[node], (target, offsets...))
                if isnothing(selection)
                    push!(fixed_reads[node], target)
                else
                    push!(selected_reads, (target, selection...))
                end
                visit(target)
                return :(nothing)
            end
            if checked
                index = rewrite(first(args))
                state = slots[target]
                return quote
                    let selected = $index
                        0 <= selected <= t || throw(BoundsError())
                        read_step(p.$(state.field), $(slot_index(state, :selected)),
                                  selected, p.epoch, $(QuoteNode(callee)))
                    end
                end
            end
            month = rewrite(first(args))
            slot = slots[target]
            return :(read_step(p.$(slot.field), $(slot_index(slot, month)),
                               $month, p.epoch, $(QuoteNode(callee))))
        end
        bound = lower(def, constants)
        return bound, [:( $(key) = $(value) ) for (key,value) in zip(def.keys[2:end], node.keys)]
    end

    function visit(node)
        haskey(graph, node) && return
        graph[node] = RelativeEdge[]
        fixed_reads[node] = Set{Instance}()
        body(node, true)
        unique!(graph[node])
        return
    end

    roots = Instance[]
    targets = Tuple{Symbol,Int}[]
    for (field, columns) in ((:values, continuous), (:discrete, discrete))
        for (column, entry) in enumerate(columns)
            name, args... = entry
            bound = map(args) do arg
                value = tryparse(Int, arg)
                isnothing(value) ? all_refs[Symbol(arg)]::Int : value
            end
            node = Instance(Symbol(name), Tuple(bound))
            is_timed(defs[node.name]) || fail(defs[node.name], "expected a monthly output Cell")
            visit(node)
            push!(roots, node)
            push!(targets, (field, column))
        end
    end
    limits = temporal_schedule(graph, roots)
    counts = Dict(field => 0 for field in NativeCells.BANKS)
    for node in limits.ordered
        result = defs[node.name].result
        field = NativeCells.BANKS[findfirst(==(result), NativeCells.SCALARS)]
        size = nextpow(2, limits.depth[node] + 1)
        slots[node] = (; field, offset=counts[field] + 1, length=size)
        counts[field] += size
    end
    for key in sort!(collect(keys(anchored)); by=key -> (key[1].name, key[1].keys, key[2]))
        field = slots[key[1]].field
        counts[field] += 1
        anchored[key] = (; field, offset=counts[field], length=1)
    end
    initialize_keys, activations = key_guards(roots, anchored, fixed_reads, selected_reads, leaf)
    steps = Expr[]
    for (id,node) in enumerate(limits.ordered)
        def = defs[node.name]
        slot = slots[node]
        name = Symbol(:scheduled_step_, id)
        expression, keys = body(node, false)
        push!(code.args, :(function $name(p::ScheduledPolicy, t::Int)::$(def.result)
            $(keys...)
            $expression
        end))
        delay = limits.delays[node]
        tail = limits.tail[node]
        activation = get(activations, node, true)
        stores = Expr[]
        for ((target, month), state) in anchored
            node == target || continue
            push!(stores, :(if t == $month
                copy_step!(p.$(slot.field), $(slot_index(slot, :t)), $(state.offset))
            end))
        end
        push!(steps, quote
            t = tick - $delay
            if 0 <= t < horizon + $tail && $activation
                write_step!($name, p, p.$(slot.field), $(slot_index(slot, :t)), t)
                $(stores...)
            end
        end)
    end
    for (node,(field,column)) in zip(roots, targets)
        slot = slots[node]
        delay = limits.delays[node]
        push!(steps, quote
            t = tick - $delay
            if 0 <= t < horizon
                @inbounds $field[t + 1, $column, i] = read_step(
                    p.$(slot.field), $(slot_index(slot, :t)), t, p.epoch, $(QuoteNode(node.name)))
            end
        end)
    end
    flush = maximum(node -> limits.delays[node] + limits.tail[node], limits.ordered; init=0)
    proj_len = leaf(:proj_len)
    point_id = leaf(:point_id)
    push!(code.args, :(function report!(p::ScheduledPolicy, values, discrete, ids, i, row)
        reset_schedule!(p, row)
        horizon = $proj_len(p)
        0 <= horizon <= size(values, 1) || error("invalid projection length $horizon")
        ids[i] = $point_id(p)
        $(initialize_keys...)
        for tick in 0:(horizon + $flush - 1)
            $(steps...)
        end
        return nothing
    end))
    plan = [(node, limits.delays[node], limits.tail[node], limits.depth[node], slots[node], graph[node])
            for node in limits.ordered]
    push!(code.args, :(const SCHEDULE_PLAN = $(QuoteNode(plan))))
    Core.eval(m, :(const ScheduledPolicy = $ScheduledPolicy))
    Core.eval(m, :(const read_step = $read_step))
    Core.eval(m, :(const compact_mask = $compact_mask))
    Core.eval(m, :(const write_step! = $write_step!))
    Core.eval(m, :(const reset_schedule! = $reset_schedule!))
    Core.eval(m, :(const copy_step! = $copy_step!))
    return code, () -> ScheduledPolicy(data, assumptions, counts)
end
