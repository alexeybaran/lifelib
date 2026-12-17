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
    powers::Vector{Tuple{Float64,Float64,Bool,Float64}}
    committed::Int
    recoveries::Int
    dense_misses::Int
end

function ScheduledPolicy(data, assumptions, counts)
    return ScheduledPolicy(data, assumptions, 0, Int32(1),
                           StepBank(Float64, counts[:reals]), StepBank(Int, counts[:integers]),
                           StepBank(Bool, counts[:booleans]),
                           fill((NaN, NaN, false, NaN), get(counts, :powers, 0)), 0, 0, 0)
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

# Policy-local values are loaded only on first demand. Failures are never
# published. A different row, changed book or checked replay starts a fresh
# epoch. The compact key bound controls storage, not which reads are legal.
@inline function policy_input(p, f::F, base, key::Int) where F
    0 <= key < NativeCells.COMPACT_KEY_COUNT || return f(p, key)
    slot = base + key
    bank = p.reals
    if bank.epochs[slot] != p.epoch
        bank.values[slot] = f(p, key)
        bank.epochs[slot] = p.epoch
    end
    return bank.values[slot]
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

function temporal_schedule(graph, roots; trim_delayed=false)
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
    # A delayed producer used only by a lagged read can finish before the
    # last logical month. Forcing it through the horizon can speculate a
    # future read past the last available tick. Keep every interior tick
    # (tick < horizon) and every tick required by a reachable consumer.
    tail = Dict(node => max(trim_delayed ? -delays[node] : 0, end_offset)
                for (node,end_offset) in tail)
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

# A final existential scan may be reused only after a successful read.
# Its first resident slot proves that the successful prefix is still in
# the ring. An unmasked producer visits consecutive months in order, and
# the first slot is overwritten before any later slot of this interval.
@inline function interval_any(p, bounds::UnitRange{Int}, offset, width, memo, endpoint, cell)
    bank = p.booleans
    lo, hi = first(bounds), last(bounds)
    start = offset + (lo & (width - 1))
    if bank.epochs[memo] == p.epoch && bank.months[memo] == lo &&
            p.integers.values[endpoint] == hi &&
            bank.months[start] == lo && bank.epochs[start] == p.epoch
        return bank.values[memo]
    end
    found = false
    for month in bounds
        if read_step(bank, offset + (month & (width - 1)), month, p.epoch, cell)
            found = true
            break
        end
    end
    bank.values[memo] = found
    bank.months[memo] = lo
    p.integers.values[endpoint] = hi
    bank.epochs[memo] = p.epoch
    return found
end

# Accept only a terminal "for i = low:high; if P(i); return true; end;
# end; return false". In particular, do not summarize accumulators, nested
# conditions, helper calls, keyed reads, or a guard on the selected month.
function bool_scan_tail(body)
    Meta.isexpr(body, :block) || return nothing
    single(block) = if Meta.isexpr(block, :block)
        items = filter(x -> !(x isa LineNumberNode), block.args)
        length(items) == 1 ? only(items) : nothing
    end
    indices = findall(x -> !(x isa LineNumberNode), body.args)
    length(indices) >= 2 || return nothing
    loop, failure = body.args[indices[end-1]], body.args[indices[end]]
    Meta.isexpr(failure, :return, 1) && only(failure.args) === false || return nothing
    Meta.isexpr(loop, :for, 2) || return nothing
    binding, block = loop.args
    Meta.isexpr(binding, :(=), 2) || return nothing
    index, bounds = binding.args
    index isa Symbol && Meta.isexpr(bounds, :call, 3) && first(bounds.args) === :(:) || return nothing
    condition = single(block)
    Meta.isexpr(condition, :if, 2) || return nothing
    success = single(condition.args[2])
    Meta.isexpr(success, :return, 1) && only(success.args) === true || return nothing
    return (; index, bounds, predicate=condition.args[1], block, position=indices[end-1])
end

# A final existential scan is equivalent to a rolling prefix at a period
# close. Prove the clock identities from the effective methods, including
# the conversion between elapsed and projection months. A prefix cannot
# replace a query made in the middle of the period.
function period_scan(def, defs)
    def.result === :Bool && def.keys == [:t] || return nothing
    scan = bool_scan_tail(def.body)
    isnothing(scan) && return nothing
    statements(block) = filter(x -> !(x isa LineNumberNode),block.args)
    lines = statements(def.body)
    length(lines) == 5 || return nothing
    guard, start, seed = lines[1:3]
    returns(stmt, v) = Meta.isexpr(stmt,:if,2) && Meta.isexpr(stmt.args[2],:block) &&
        statements(stmt.args[2]) == [Expr(:return,v)]
    returns(guard,false) && returns(seed,true) && Meta.isexpr(start,:(=),2) || return nothing
    call(x,f,n) = Meta.isexpr(x,:call,n+1) && first(x.args) === f
    function cell(x, args, result)
        Meta.isexpr(x,:call) && x.args[2:end] == args || return nothing
        c = get(defs,first(x.args),nothing)
        !isnothing(c) && c.result === result && length(c.keys) == length(args) || return nothing
        return c
    end
    timed(x,result) = begin
        c = cell(x,[:t],result)
        !isnothing(c) && is_timed(c) ? single_return(c) : nothing
    end
    call(guard.args[1],:!,1) || return nothing
    active = guard.args[1].args[2]
    test = timed(active,:Bool)
    Meta.isexpr(test,:comparison,5) || return nothing
    _,_,elapsed,_,stop = test.args
    test == :(0 <= $elapsed < $stop) && !isnothing(cell(stop,[], :Int)) || return nothing
    clock = timed(elapsed,:Int)
    call(clock,:+,2) && clock.args[3] === :t || return nothing
    offset = clock.args[2]
    isnothing(cell(offset,[],:Int)) && return nothing

    # max(entry, first):min(first + width, horizon) - 1
    _,lo,hi = scan.bounds.args
    first_month, rhs = start.args
    first_month isa Symbol && first_month ∉ (:t,scan.index) || return nothing
    call(lo,:max,2) && lo.args[3] === first_month || return nothing
    entry = lo.args[2]
    entry_cell = cell(entry,[],:Int)
    !isnothing(entry_cell) && single_return(entry_cell) == :(max(0,-$offset)) || return nothing
    call(hi,:-,2) && hi.args[3] === 1 && call(hi.args[2],:min,2) || return nothing
    _,limit,horizon = hi.args[2].args
    call(limit,:+,2) && limit.args[2] === first_month || return nothing
    width = limit.args[3]
    width isa Int && width > 0 && !isnothing(cell(horizon,[],:Int)) || return nothing
    # Start = width * fld(elapsed(t),width) - offset.
    Meta.isexpr(rhs,:call,2) || return nothing
    scale = rhs.args[2]
    call(scale,:*,2) && scale.args[2] === width && call(scale.args[3],:-,2) || return nothing
    scale.args[3].args[3] === 1 || return nothing
    year = scale.args[3].args[2]
    timed(year,:Int) == :(fld($elapsed,$width) + 1) || return nothing
    origin = cell(rhs,[scale],:Int)
    !isnothing(origin) && single_return(origin) == :($(only(origin.keys)) - $offset) || return nothing
    condition = seed.args[1]
    Meta.isexpr(condition,:&&,2) && condition.args[1] == :($first_month < $entry) &&
        !isnothing(cell(condition.args[2],[],:Bool)) || return nothing
    event = cell(scan.predicate,[scan.index],:Bool)
    !isnothing(event) && is_timed(event) || return nothing
    return (; active, elapsed, width, lo, hi, event=event.name, head=lines[1:3])
end

function period_close_reads(reader, name, plan, defs)
    (; active, elapsed, width) = plan
    function closes(x, result, formula)
        Meta.isexpr(x,:call,2) && x.args[2] === :t || return false
        c = get(defs,first(x.args),nothing)
        !isnothing(c) && c.keys == [:t] && c.result === result && single_return(c) == formula
    end
    function excludes_open(x)
        Meta.isexpr(x,:||,2) && return any(excludes_open,x.args)
        Meta.isexpr(x,:call,2) && first(x.args) === :! &&
            closes(x.args[2], :Bool, :($active && mod($elapsed + 1,$width) == 0))
    end
    dominated = false
    function safe(x)
        x isa Expr && x.head ∉ (:inert,:quote) || return true
        if Meta.isexpr(x,:call) && first(x.args) === name
            length(x.args)==2 && is_timed(reader) || return false
            arg = x.args[2]
            return (dominated && arg === :t) ||
                closes(arg,:Int,:(t + $(width-1) - mod($elapsed,$width)))
        end
        all(safe,x.args)
    end
    for stmt in reader.body.args
        safe(stmt) || return false
        if Meta.isexpr(stmt,:if,2) && terminates(stmt.args[2]) && excludes_open(stmt.args[1])
            dominated = true
        end
    end
    true
end

function lower_period_scans!(defs, outputs)
    lowered = Symbol[]
    for name in sort!(collect(keys(defs)))
        name in outputs && continue
        def = defs[name]
        plan = period_scan(def,defs)
        isnothing(plan) && continue
        all(c -> period_close_reads(c,name,plan,defs),values(defs)) || continue
        # Preserve early success, entry state and the original exclusive
        # horizon. Read the prior prefix first, as the source visits months
        # in ascending order and skips later predicates after a success.
        (; lo, hi, event, head) = plan
        body = quote
            $(head...)
            if t > $lo && $name(t - 1)
                return true
            end
            return $lo <= t <= $hi && $event(t)
        end
        defs[name] = NativeCells.Cell(name,def.keys,def.result,body,def.location)
        push!(lowered,name)
    end
    lowered
end

function memo_scan!(def, emitted, defs, slots, stored, tagged, activations, counts, primitive)
    def.result === :Bool && def.keys == [:t] || return false
    src = bool_scan_tail(def.body)
    isnothing(src) && return false
    Meta.isexpr(src.predicate, :call, 2) && src.predicate.args[2] === src.index || return false
    name = first(src.predicate.args)
    name isa Symbol && haskey(defs, name) || return false
    producer = defs[name]
    producer.result === :Bool && producer.keys == [:t] || return false
    target = Instance(name, ())
    target in stored && target in tagged && !haskey(activations, target) || return false
    slot = slots[target]
    slot.field === :booleans && ispow2(slot.length) || return false
    out = bool_scan_tail(emitted)
    isnothing(out) && return false
    out.index === src.index || return false
    expected = :(read_step(p.booleans, $(slot_index(slot, out.index)), $(out.index),
                            p.epoch, $(QuoteNode(name))))
    out.predicate == expected || return false
    # Allocate disjoint policy-local storage after all phase and anchor
    # slots. The Bool bank's epoch also validates the upper endpoint.
    memo = (counts[:booleans] += 1)
    endpoint = (counts[:integers] += 1)
    bounds = Symbol("#scheduled_interval")
    emitted.args[out.position] = quote
        let $bounds = $(out.bounds)
            if $primitive && $bounds isa UnitRange{Int} &&
                    0 <= Base.first($bounds) <= Base.last($bounds) &&
                    Base.last($bounds) - Base.first($bounds) < $(slot.length)
                return interval_any(p, $bounds, $(slot.offset), $(slot.length),
                                    $memo, $endpoint, $(QuoteNode(name)))
            end
            for $(out.index) in $bounds
                $(out.block)
            end
        end
    end
    return true
end

# Recompute the mask for each policy, including when a loaded worker
# changes books. If a speculative lookup fails, keep the full schedule.
# The original selector and its errors remain at the actual read site.
# A validated list (when requested) preserves positions, including repeated
# keys. A negative length marks the entire list unavailable. Publish the
# length last so that a failed lookup can never expose a partial list.
function compact_mask(p, count::F, lookup::G, ::Val{slot}=Val(0)) where {F,G,slot}
    slot == 0 || (p.integers.values[slot] = -1)
    try
        n = count(p)
        0 <= n <= NativeCells.COMPACT_KEY_COUNT || return typemax(UInt64)
        bits = zero(UInt64)
        for j in 0:(n - 1)
            key = lookup(p, j)
            0 <= key < NativeCells.COMPACT_KEY_COUNT || return typemax(UInt64)
            slot == 0 || (p.integers.values[slot + 1 + j] = key)
            bits |= UInt64(1) << key
        end
        slot == 0 || (p.integers.values[slot] = n)
        return bits
    catch err
        err isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
        return typemax(UInt64)
    end
end

# Seed roots and absolute reads unconditionally. Each selector contributes
# a union of possible keys. Propagate it through ordinary reads (including
# delayed recurrences) until stable. No condition may suppress a direct read.
function key_guards(roots, anchored, fixed, selected, leaf, reserve=nothing, dependencies=nothing)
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
        isnothing(dependencies) || (dependencies[node] = needed[node])
        tests = Expr[]
        for domain in sort!(collect(keys(needed[node])); by=d -> (d.count, d.lookup))
            mask = get!(masks, domain) do
                name = Symbol(:active_keys_, length(masks) + 1)
                cache = isnothing(reserve) ? Expr[] : [:(Val($(reserve(domain))))]
                push!(init, :($name = compact_mask(p, $(leaf(domain.count)), $(leaf(domain.lookup)), $(cache...))))
                name
            end
            bits = needed[node][domain]
            push!(tests, :(($mask & $bits) != 0))
        end
        guards[node] = reduce((a,b) -> :($a || $b), tests)
    end
    return init, guards
end

# Propose one short ordered key vector from this book, using the same
# generated native lookup and count methods as the actual policy validator.
# No projection values are evaluated. Unsupported or failing rows do not
# vote. A proposal only affects speed: every subsequent row is revalidated.
function dense_candidate(data, assumptions, domain, leaves, leaf_name)
    hasproperty(data, :point_id) && data.point_id isa AbstractVector || return nothing
    probe = Module(:SelectorProbe)
    Core.eval(probe, :(const ScheduledPolicy = $ScheduledPolicy))
    for name in sort!(collect(keys(leaves)))
        Core.eval(probe, deepcopy(leaves[name]))
    end
    nkeys = Base.invokelatest(getfield, probe, leaf_name(domain.count))
    lookup = Base.invokelatest(getfield, probe, leaf_name(domain.lookup))
    p = ScheduledPolicy(data, assumptions, Dict(field => 0 for field in NativeCells.BANKS))
    votes = Dict{Tuple,Int}()
    for row in 0:(length(data.point_id)-1)
        p.row = row
        try
            n = Base.invokelatest(nkeys, p)
            1 <= n <= 4 || continue
            ids = ntuple(j -> Base.invokelatest(lookup, p, j-1), n)
            all(k -> 0 <= k < NativeCells.COMPACT_KEY_COUNT, ids) && allunique(ids) || continue
            votes[ids] = get(votes, ids, 0) + 1
        catch problem
            problem isa Union{InterruptException, OutOfMemoryError, StackOverflowError} && rethrow()
        end
    end
    isempty(votes) && return nothing
    first(sort!(collect(keys(votes)); by=ids -> (-votes[ids], ids)))
end

# The handover caches the last pair at each power site. Keep the exponent
# dispatch as well as both signed zeros. An exception never fills a site.
@inline scheduled_power(p, site, x, y) = x ^ y
@inline function scheduled_power(p, site, x::Float64, y::Union{Int,Float64})
    b = Float64(y)
    isfinite(x) && isfinite(b) && b == y || return x ^ y
    u, v, integral, answer = p.powers[site]
    if integral != (y isa Int) || !isequal(u, x) || !isequal(v, b)
        answer = x ^ y
        p.powers[site] = (x, b, y isa Int, answer)
    end
    return answer
end

function cache_powers!(expr, counts)
    expr isa Expr || return expr
    expr.head in (:inert, :quote) && return expr
    for i in eachindex(expr.args)
        expr.args[i] = cache_powers!(expr.args[i], counts)
    end
    # Leave Julia's literal_pow lowering intact.
    if Meta.isexpr(expr, :call, 3) && first(expr.args) === :^ && !(expr.args[3] isa Integer)
        counts[:powers] += 1
        return :(scheduled_power(p, $(counts[:powers]), $(expr.args[2]), $(expr.args[3])))
    end
    return expr
end

# Native locals carry the typed value and whether this instance completed.
# A missing or failed value takes the original checked path only if demanded.
struct TickValue{T}
    value::T
    ready::Bool
end
schedule_register(id, age) = Symbol("#scheduled_", id, "_", age)

function checked_local(local_name, slot, month, name)
    index = slot_index(slot, month)
    :($local_name.ready ? $local_name.value :
      read_step(p.$(slot.field), $index, $month, p.epoch, $(QuoteNode(name))))
end

# One handler per group replaces the checked emitter's per-step handlers.
# On a speculative fault, publish the same error to the ring (and any anchor)
# and resume at its successor. Completed steps and outputs never run twice.
function flush_group!(steps, forward, recover)
    isempty(forward) && return
    push!(steps, quote
        resume_at = 0
        cursor = 0
        while true
            try
                $(forward...)
                break
            catch problem
                problem isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
                cursor > 0 || rethrow()
                $(recover...)
                resume_at = cursor + 1
                cursor = 0
            end
        end
    end)
    empty!(forward)
    empty!(recover)
end

function native_steps!(initial, steps, phases, stored, ages)
    # Rotate all ages before any phase. A lagged consumer can precede
    # its producer in this tick, including across handler groups.
    groups, forward, recover = Expr[], Expr[], Expr[]
    for phase in phases
        (; node, id, result, slot, name, args, delay, tail, activation, stores) = phase
        current = schedule_register(id, 0)
        empty = :(TickValue(zero($result), false))
        for age in get(ages, node, 0):-1:1
            prev = schedule_register(id, age - 1)
            push!(initial, :($prev = $empty))
            push!(steps, :($(schedule_register(id, age)) = $prev))
        end
        push!(steps, :($current = $empty))
        index = slot_index(slot, :t)
        bank = :(p.$(slot.field))
        save = node in stored ? quote
            @inbounds $bank.values[$index] = $current.value
            @inbounds $bank.months[$index] = t
            @inbounds $bank.epochs[$index] = p.epoch
        end : nothing
        push!(forward, quote
            t = tick - $delay
            if resume_at <= $id && 0 <= t < horizon + $tail && $activation
                cursor = $id
                $current = TickValue($name(p, t, $(args...)), true)
                cursor = 0
                $save
                $(stores...)
            end
        end)
        push!(recover, quote
            if cursor == $id
                t = tick - $delay
                $bank.failures[$index] = problem
                $bank.months[$index] = t
                $bank.epochs[$index] = -p.epoch
                $(stores...)
            end
        end)
        length(forward) == 16 && flush_group!(groups, forward, recover)
    end
    flush_group!(groups, forward, recover)
    append!(steps, groups)
end

# A source prefix of the form "if !flag(t) [|| ...]; return literal; end"
# cannot consume other direct numeric arguments while flag(t) is false.
# Require the flag itself to be an unconditional earlier Bool register.
function leading_guard(phase, phases, identifiers, defs)
    body = defs[phase.node.name].body
    Meta.isexpr(body, :block) || return 0
    i = findfirst(x -> !(x isa LineNumberNode), body.args)
    isnothing(i) && return 0
    stmt = body.args[i]
    Meta.isexpr(stmt, :if, 2) || return 0
    cond, exit = stmt.args
    Meta.isexpr(exit, :block) || return 0
    branch = filter(x -> !(x isa LineNumberNode), exit.args)
    length(branch) == 1 && Meta.isexpr(only(branch), :return, 1) &&
        only(only(branch).args) isa Number || return 0
    Meta.isexpr(cond, :||) && (cond = first(cond.args))
    Meta.isexpr(cond, :call, 2) && cond.args[1] === :! || return 0
    test = cond.args[2]
    Meta.isexpr(test, :call, 2) && test.args[1] isa Symbol && test.args[2] === :t || return 0
    id = get(identifiers, Instance(test.args[1], ()), 0)
    id > 0 && schedule_register(id, 0) in phase.args || return 0
    flag = phases[id]
    flag.result === :Bool && flag.delay == 0 && flag.activation === true || return 0
    return id
end

# Propagate only across same-tick primitive arguments, backwards in schedule
# order. An output, a checked reader, a lag, or disagreement between readers
# blocks elision. A zero placeholder is passed only to an unused argument:
# it cannot be put in a ring, published or inspected by a demanded formula.
function direct_guards(phases, identifiers, defs, roots, stored, ages, pure, finish)
    demand = Dict{Symbol,Int}()
    guards = Dict{Int,Symbol}()
    for phase in Iterators.reverse(phases)
        (; id, node, delay, args, result) = phase
        flag = get(demand, schedule_register(id, 0), 0)
        if 0 < flag < id && delay == 0 && result === :Float64 &&
                (!finish || phases[flag].tail >= phase.tail) &&
                node ∉ roots && node ∉ stored && get(ages, node, 0) == 0 && pure(node.name)
            guards[id] = schedule_register(flag, 0)
        else
            flag = delay == 0 ? leading_guard(phase, phases, identifiers, defs) : 0
        end
        for input in args
            demand[input] = get(demand, input, flag) == flag ? flag : 0
        end
    end
    return guards
end

# Replay the binary64 arithmetic of gpu-pilot/BACKEND-SPEC §6b. Use RT from
# the pinned Julia generator's runtime. Exceptional inputs stay on the
# checked Julia expression, including a demanded domain error.
@inline replay_pow(x,y) = x ^ y
@inline function replay_pow(x::Float64, y::Union{Int,Float64})
    x > 0 && isfinite(y) && y == Float64(y) || return x ^ y
    RT.powcore(x,Float64(y))
end
@inline function replay_rate(x::Float64, exponent, decrease)
    rate = decrease ? -x : x
    if rate < -1 || !isfinite(rate) || exponent <= 0
        return decrease ? 1 - (1 - x)^exponent : (1 + x)^exponent - 1
    end
    value = RT.pyexpm1(Float64(exponent) * RT.log1pcore(rate))
    decrease ? -value : value
end
@inline replay_rate(x,e,decrease) = decrease ? 1 - (1 - x)^e : (1 + x)^e - 1
@inline replay_scale(x,r,minus) = minus ? x * (1 - r) : x * (1 + r)
@inline replay_scale(x::Float64,r::Float64,minus) = minus ? x - x*r : x + x*r

# gen.jl's month_cached pure calls. Keep the last logical month and
# publish only successful computations. Policy reset invalidates all keys.
@inline function replay_month(f, p, bank, slot, t, keys...)
    if bank.epochs[slot] == p.epoch && bank.months[slot] == t
        return bank.values[slot]
    end
    value = f(p,t,keys...)
    bank.values[slot] = value
    bank.months[slot] = t
    bank.epochs[slot] = p.epoch
    return value
end

# A stateless monthly formula may throw under a guard that varies by
# month. Follow local assignments to a fixed point and propagate through
# the acyclic pure graph. A helper's month-derived argument can be called
# year, index, etc. The same helper may also receive a constant elsewhere.
function replay_raises(defs, name, memo, parameters=(:t,))
    key = (name, parameters)
    haskey(memo,key) && return memo[key]
    timed = Set{Symbol}(parameters)
    mentions(x) = x isa Symbol ? x in timed :
        x isa Expr && x.head ∉ (:quote,:inert) && any(mentions,x.args)
    function assignments(x)
        x isa Expr && x.head ∉ (:quote,:inert) || return
        if x.head in (:(=),:(+=),:(-=),:(*=),:(/=)) && x.args[1] isa Symbol && mentions(x.args[2])
            push!(timed,x.args[1])
        end
        foreach(assignments,x.args)
    end
    body = defs[name].body
    while true
        n = length(timed)
        assignments(body)
        length(timed)==n && break
    end
    # A clock expression can flow through arithmetic into a helper. A
    # separate Cell result is its own value domain (e.g. attained age),
    # not a clock argument. Its own guards are classified independently.
    clock_arg(x) = x isa Symbol ? x in timed :
        x isa Expr && x.head ∉ (:quote,:inert) &&
        !(x.head === :call && haskey(defs,first(x.args))) && any(clock_arg,x.args)
    function raises(x, guarded)
        x isa Expr && x.head ∉ (:quote,:inert) || return false
        if x.head === :call
            op = first(x.args)
            guarded && op in (:error,:throw) && return true
            if haskey(defs,op)
                derived = Tuple(k for (k,a) in zip(defs[op].keys,x.args[2:end]) if clock_arg(a))
                replay_raises(defs,op,memo,derived) && return true
            end
        elseif x.head in (:if,:elseif,:&&,:||)
            guarded |= mentions(first(x.args))
        end
        any(a -> raises(a,guarded),x.args)
    end
    memo[key] = raises(body,false)
end

# Transform a fresh expression tree, never the editable Cell definitions.
# Restrict rate exponents to numeric literals or literal fractions, and
# growth/survival factors to a single value after reference substitution.
function replay_formula(body, defs, refs, sites)
    one_literal(x) = x isa Union{Float64,Int} && x == 1
    binary(x,op) = Meta.isexpr(x,:call,3) && first(x.args) === op
    function factor(x)
        if binary(x,:+) || binary(x,:-)
            op,a,b = x.args
            one_literal(a) && return (b,op === :-)
            op === :+ && one_literal(b) && return (a,false)
        end
        nothing
    end
    function single(x)
        x isa Symbol && return x ∉ refs
        Meta.isexpr(x,:call) || return false
        first(x.args) in (:Int,:Float64) && length(x.args)==2 && return single(x.args[2])
        haskey(defs,first(x.args))
    end
    function product(a,b)
        for (amount,f) in ((a,b),(b,a))
            parsed = factor(f)
            isnothing(parsed) && continue
            rate,minus = parsed
            single(rate) || continue
            push!(sites, minus ? :survival : :growth)
            return :(replay_scale($amount,$rate,$minus))
        end
        :($a * $b)
    end
    function lower(x)
        x isa Expr && x.head ∉ (:inert,:quote) || return x
        if binary(x,:-)
            a,b = x.args[2:3]
            for (base,unit,decrease) in ((a,b,false),(b,a,true))
                one_literal(unit) && binary(base,:^) || continue
                parsed = factor(base.args[2])
                isnothing(parsed) && continue
                rate,minus = parsed
                minus == decrease && !(rate isa Number || rate in refs) || continue
                exponent = base.args[3]
                if binary(exponent,:/) && all(v -> v isa Union{Int,Float64}, exponent.args[2:3])
                    exponent = exponent.args[2] / exponent.args[3]
                end
                exponent isa Float64 && isfinite(exponent) && exponent > 0 || continue
                push!(sites, decrease ? :stable_decrement : :stable_rate)
                return :(replay_rate($(lower(rate)), $exponent, $decrease))
            end
        end
        if Meta.isexpr(x,:call) && first(x.args) === :* && length(x.args) >= 3
            return foldl(product, map(lower,x.args[2:end]))
        end
        binary(x,:^) && !(x.args[3] isa Integer) &&
            return :(replay_pow($(lower(x.args[2])), $(lower(x.args[3]))))
        Expr(x.head, map(lower,x.args)...)
    end
    lower(body)
end

# Like gen.jl's K, store exactly the typed scalar constants reachable from
# the scheduled methods. Emit dependencies before their users. Failed
# speculative construction is handled by the ordinary checked driver.
function replay_constants!(code, defs, leaves, leaf_name, constants)
    bymethod = Dict(leaf_name(n)=>n for n in keys(leaves) if isempty(defs[n].keys))
    fields, steps = Expr[], Expr[]
    values = Symbol[]
    refs = Dict{Symbol,Symbol}()
    function bind(name)
        haskey(refs,name) && return refs[name]
        inputs = Symbol[]
        function lower(node)
            node isa Expr && node.head ∉ (:inert,:quote) || return node
            if Meta.isexpr(node,:call,2) && last(node.args) === :p && haskey(bymethod,first(node.args))
                dep = bind(bymethod[first(node.args)])
                dep in inputs || push!(inputs,dep)
                return dep
            end
            Expr(node.head, map(lower,node.args)...)
        end
        method = leaves[name]
        fn = Meta.isexpr(method,:macrocall) ? last(method.args) : method
        body = lower(fn.args[2])
        key = Symbol("#constant_",name)
        helper = Symbol(:replay_constant_,name)
        kind = defs[name].result
        push!(code.args, :(@inline function $helper(p, $(inputs...))::$kind
            $body
        end))
        push!(fields, :($key::$kind))
        push!(steps, :($key = $helper(p, $(inputs...))))
        push!(values,key)
        refs[name] = key
    end
    foreach(bind,sort!(collect(constants)))
    push!(code.args, :(struct PolicyConstants
        $(fields...)
    end))
    push!(code.args, :(@inline function policy_constants(p)
        $(steps...)
        PolicyConstants($(values...))
    end))
    push!(code.args, :(const REPLAY_CONSTANTS = $(QuoteNode(Tuple(values)))))
end

# Primitive current arguments follow the release emitter. The wide variant
# respects each shifted phase window, static anchor and active key mask.
# When direct flush is enabled every phase retains its own shifted bounds
# outside the common interval. The checked fallback remains available for
# any speculative fault, including those after the first delayed output.
function compact_steps!(code, phases, stored, roots, targets, identifiers, slots, signatures,
                        initialize_keys, flush, ages, bindings, guards, finish, tagged, interior, dense,
                        replay=false)
    extra = finish ? flush : 0
    # Handover gen.jl month_ng: max(delay) <= tick < horizon implies
    # 0 <= tick - delay < horizon + tail for every phase and output.
    # No separate functions or loops: lag registers and the commit frontier
    # stay in one frame through the prologue, interior and delayed tail.
    first_full = maximum(phase -> phase.delay, phases; init=0)
    full, full_rotate, full_outputs = Expr[], Expr[], Expr[]
    last_activation = nothing
    group = Expr(:block)
    mask_groups = 0
    direct, checked = Expr[], Expr[]
    seed, rotate, transfer = Expr[], Expr[], Expr[]
    outputs, resumed = Expr[], Expr[]
    masks = [assignment.args[1] for assignment in initialize_keys]
    record = Symbol("#policy_constants")
    zeroes = Expr[]
    for phase in phases
        (; node, id, name, args, slot, delay, tail, activation, stores) = phase
        current = schedule_register(id, 0)
        index = slot_index(slot, :t)
        bank = :(p.$(slot.field))
        # The false specialization ignores the placeholder arguments and
        # resolves every current read lazily from the checked bank instead.
        fallback = Symbol(:checked_step_, id)
        args0 = Any[:(zero($kind)) for (_,kind) in signatures[id]]
        replay && pushfirst!(args0, :nothing)
        push!(code.args, :(@noinline function $fallback(p::ScheduledPolicy, t::Int)
            $name(p, t, false, $(args0...))
        end))
        push!(checked, quote
            t = tick - $delay
            if 0 <= t < horizon + $tail && $activation
                write_step!($fallback, p, $bank, $index, t)
                $(stores...)
            end
        end)
        if !isnothing(dense)
            node in dense.skip && continue
            activation = true
        end
        actual = replay ? [record; args] : args
        expression = :($name(p, t, true, $(actual...)))
        replay && push!(zeroes, :($current = zero($(phase.result))))
        haskey(guards, id) && (expression = :($(guards[id]) ? $expression : 0.0))
        work = Expr(:block, :($current = $expression))
        if get(ages, node, 0) == 1
            delay == 0 && activation === true || error("uncovered register history")
            previous = schedule_register(id, 1)
            push!(seed, :($previous = zero($(phase.result))))
            interior && push!(full_rotate, :($previous = $current))
            push!(rotate, extra > tail ? :(tick < horizon + $tail && ($previous = $current)) :
                                         :($previous = $current))
            # The checked flush consumes the final in-horizon predecessor.
            # Earlier writes have no reader when only age-one locals are used.
            if !finish && flush > 0 && node ∉ stored
                push!(transfer, quote
                    @inbounds $bank.values[$index] = $previous
                    @inbounds $bank.months[$index] = t
                    @inbounds $bank.epochs[$index] = p.epoch
                end)
            end
        end
        if finish && node in stored && node ∉ tagged
            # Every direct reader has proved its slot. A checked replay
            # rebuilds all tags and starts from a fresh policy epoch.
            push!(work.args, :(@inbounds $bank.values[$index] = $current))
        elseif node in stored
            push!(work.args, quote
                @inbounds $bank.values[$index] = $current
                @inbounds $bank.months[$index] = t
                @inbounds $bank.epochs[$index] = p.epoch
                $(stores...)
            end)
        end
        if interior
            # Combine only consecutive, identical key predicates. All tests
            # depend exclusively on the current policy's validated masks.
            # Source order, activity guards and actual reads are unchanged.
            if !isequal(activation, last_activation)
                group = Expr(:block)
                if activation === true
                    push!(full, group)
                else
                    push!(full, Expr(:if, activation, group))
                    mask_groups += 1
                end
                last_activation = activation
            end
            push!(group.args, :(t = tick - $delay), work)
        end
        # Extra ticks obey the same shifted time window as checked writes.
        # The upper bound is redundant if this phase ends at the last tick.
        if extra > delay + tail
            push!(direct, quote
                t = tick - $delay
                if 0 <= t < horizon + $tail && $activation
                    $work
                end
            end)
        elseif delay == 0 && activation === true
            push!(direct, :(t = tick), work)
        else
            push!(direct, quote
                t = tick - $delay
                if t >= 0 && $activation
                    $work
                end
            end)
        end
    end
    for (node, (field, column)) in zip(roots, targets)
        slot = slots[node]
        id = identifiers[node]
        current = schedule_register(id, 0)
        delay = phases[id].delay
        interior && push!(full_outputs, :(@inbounds $field[tick - $delay + 1, $column, i] = $current))
        publish = extra > delay ? :(0 <= t < horizon) : :(t >= 0)
        push!(outputs, quote
            t = tick - $delay
            if $publish
                @inbounds $field[t+1, $column, i] = $current
            end
        end)
        push!(resumed, quote
            t = tick - $delay
            if 0 <= t < horizon
                @inbounds $field[t+1, $column, i] = read_step(
                    p.$(slot.field), $(slot_index(slot, :t)), t, p.epoch, $(QuoteNode(node.name)))
            end
        end)
    end
    boundary = quote
        $(direct...)
        $(rotate...)
        p.committed = -1
        $(outputs...)
    end
    cycle = if interior
        push!(code.args, :(const INTERIOR_START = $first_full))
        push!(code.args, :(const INTERIOR_MASK_GROUPS = $mask_groups))
        quote
            if $first_full <= tick < horizon
                $(full...)
                $(full_rotate...)
                p.committed = -1
                $(full_outputs...)
            else
                $boundary
            end
        end
    else
        boundary
    end
    driver = quote
        $(seed...)
        $(bindings...)
        for tick in 0:$(extra == 0 ? :(horizon-1) : :(horizon + $extra - 1))
            $cycle
            p.committed = tick + 1
        end
        if horizon > 0
            t = horizon - 1
            $(transfer...)
        end
    end
    if replay
        isempty(ages) && isempty(bindings) && finish && interior ||
            error("replay needs typed rings and the complete monthly schedule")
        # The checked boundary and the guard-free interior share all Cell
        # methods and rings. As in gen.jl, each returns current quantities
        # and discrete states. Publication uses the owning Cell's delay.
        continuous, discrete_values = Expr[], Expr[]
        edge_writes, inner_writes = Expr[], Expr[]
        for (node,(field,column)) in zip(roots,targets)
            id = identifiers[node]
            delay = phases[id].delay
            current = schedule_register(id,0)
            if field === :values
                push!(continuous, :(Float64($current)))
                v = :(qv[$column])
            else
                push!(discrete_values, :(Int64($current)))
                v = :(dv[$column])
            end
            store = :(@inbounds $field[tick - $delay + 1, $column, i] = $v)
            push!(inner_writes,store)
            push!(edge_writes,:(if 0 <= tick - $delay < horizon; $store; end))
        end
        result = :(return (($(continuous...),), ($(discrete_values...),)))
        push!(code.args, quote
            @inline function month(p, $record::PolicyConstants, tick, horizon, $(masks...))
                $(zeroes...)
                $(direct...)
                $result
            end
            @inline function month_ng(p, $record::PolicyConstants, tick, horizon, $(masks...))
                $(zeroes...)
                $(full...)
                $result
            end
        end)
        edge = quote
            qv,dv = month(p,k,tick,horizon,$(masks...))
            p.committed = -1
            $(edge_writes...)
            p.committed = tick + 1
        end
        driver = quote
            k = policy_constants(p)
            for tick in 0:min($first_full,horizon + $flush)-1
                $edge
            end
            for tick in $first_full:horizon-1
                qv,dv = month_ng(p,k,tick,horizon,$(masks...))
                p.committed = -1
                $(inner_writes...)
                p.committed = tick + 1
            end
            for tick in max($first_full,horizon):horizon+$flush-1
                $edge
            end
        end
    end
    push!(code.args, quote
        @noinline function compact_run!(p::ScheduledPolicy, values, discrete, i, horizon, $(masks...))
            $driver
            return nothing
        end
        @noinline function checked_ticks!(p::ScheduledPolicy, values, discrete, i, horizon, first_tick,
                                          $(masks...))
            for tick in first_tick:(horizon + $flush - 1)
                $(checked...)
                if tick >= p.committed
                    $(resumed...)
                end
            end
            return nothing
        end
    end)
    dispatch = Expr[]
    if !isnothing(dense)
        (; ids, bits, slot, skip) = dense
        mask = only(masks)
        matched = :($mask == $bits && p.integers.values[$slot] == $(length(ids)))
        for (j, key) in enumerate(ids)
            matched = :($matched && p.integers.values[$(slot + j)] == $key)
        end
        # The original checked graph contains every instance, and takes
        # no direct inputs. Use it unchanged on a different or failed lookup.
        push!(dispatch, quote
            if !$matched
                p.dense_misses += 1
                p.recoveries += 1
                return checked_ticks!(p, values, discrete, i, horizon, 0, $(masks...))
            end
        end)
        push!(code.args, :(const DENSE_KEYS = $(QuoteNode(ids))))
        push!(code.args, :(const DENSE_SKIPPED = $(length(skip))))
    end
    # A speculative fault rebuilds history with deferred errors but never
    # publishes a tick twice, even with a fused reduction and mixed delays.
    return quote
        p.committed = 0
        $(dispatch...)
        try
            compact_run!(p, values, discrete, i, horizon, $(masks...))
        catch problem
            problem isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
            p.committed < 0 && rethrow()
            reset_schedule!(p, p.row)
            p.recoveries += 1
            return checked_ticks!(p, values, discrete, i, horizon, 0, $(masks...))
        end
        if $(finish ? 0 : flush) > 0
            checked_ticks!(p, values, discrete, i, horizon, horizon, $(masks...))
        end
    end
end

function scheduled_report(m, continuous, discrete, data, assumptions, months)
    handover = isdefined(@__MODULE__, :POC7_HANDOVER) && getfield(@__MODULE__, :POC7_HANDOVER) === true
    wide = handover && isdefined(@__MODULE__, :POC7_WIDE) && getfield(@__MODULE__, :POC7_WIDE) === true
    turbo = wide && isdefined(@__MODULE__, :POC7_TURBO) && getfield(@__MODULE__, :POC7_TURBO) === true
    validated_inputs = turbo && isdefined(@__MODULE__, :POC7_VA22) && getfield(@__MODULE__, :POC7_VA22) === true
    finish = validated_inputs && isdefined(@__MODULE__, :POC7_FLUSH) && getfield(@__MODULE__, :POC7_FLUSH) === true
    interior = finish && isdefined(@__MODULE__, :POC7_INTERIOR) && getfield(@__MODULE__, :POC7_INTERIOR) === true
    replay = isdefined(@__MODULE__, :POC7_REPLAY) && getfield(@__MODULE__, :POC7_REPLAY) === true &&
             isdefined(@__MODULE__, :POC7_COMPACT) && getfield(@__MODULE__, :POC7_COMPACT) === true
    replay && !interior && error("replay requires the complete native CPU schedule")
    policy_constants = Set{Symbol}()
    month_cached = Dict{Instance,Int}()
    month_raises = Dict{Tuple{Symbol,Tuple},Bool}()
    rewrite_sites = Symbol[]
    specialize = interior && isdefined(@__MODULE__, :POC7_DENSE) && getfield(@__MODULE__, :POC7_DENSE) === true
    dense = nothing
    scalar_selectors = Ref(0)
    reuse_intervals = !replay && interior && isdefined(@__MODULE__, :POC7_RANGE) && getfield(@__MODULE__, :POC7_RANGE) === true
    interval_sites = 0
    tagged = Set{Instance}()
    hoist_math = turbo && (!isdefined(@__MODULE__, :POC7_TURBO_MATH) || getfield(@__MODULE__, :POC7_TURBO_MATH))
    short_lags = !replay && turbo && (!isdefined(@__MODULE__, :POC7_TURBO_LAGS) || getfield(@__MODULE__, :POC7_TURBO_LAGS))
    compact = false
    dynamic = Ref(false)
    primitive = Symbol("#scheduled_use_local")
    identifiers = Dict{Instance,Int}()
    stored = Set{Instance}()
    ages = Dict{Instance,Int}()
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
    if replay
        isdefined(@__MODULE__, :RT) || error("missing pinned Julia replay runtime")
        outputs = Set(Symbol(first(c)) for c in Iterators.flatten((continuous,discrete)))
        prefixes = lower_period_scans!(defs,outputs)
        for name in sort!(collect(Base.keys(defs)))
            c = defs[name]
            revised = replay_formula(c.body, defs, refs, rewrite_sites)
            defs[name] = NativeCells.Cell(name,c.keys,c.result,revised,c.location)
        end
        Core.eval(m, :(const replay_rate = $replay_rate))
        Core.eval(m, :(const replay_scale = $replay_scale))
        Core.eval(m, :(const replay_pow = $replay_pow))
        Core.eval(m, :(const replay_month = $replay_month))
    end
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
    # Pure leaves may be emitted during graph discovery. Reserve all slots
    # from one counter per bank before, during and after temporal layout.
    counts = Dict(field => 0 for field in NativeCells.BANKS)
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
        # Descending recurrences need only the last computed prefix. Reuse
        # one typed slot per recurrence within an epoch. A backwards request
        # rebuilds from the guard rather than reading a later prefix.
        resume, save = nothing, nothing
        if wide
            field = NativeCells.BANKS[findfirst(==(c.result), NativeCells.SCALARS)]
            counts[field] += 1
            slot = counts[field]
            resume = quote
                bank = p.$field
                state = bank.epochs[$slot]
                if (state == p.epoch || state == -p.epoch) && bank.months[$slot] <= stop
                    value = bank.values[$slot]
                    failure = state < 0 ? bank.failures[$slot] : nothing
                    if bank.months[$slot] == stop
                        isnothing(failure) || throw(failure)
                        return value
                    end
                    begin_at = bank.months[$slot] + 1
                end
            end
            save = quote
                if stop >= $start
                    bank.months[$slot] = stop
                    bank.values[$slot] = value
                    isnothing(failure) || (bank.failures[$slot] = failure)
                    bank.epochs[$slot] = isnothing(failure) ? p.epoch : -p.epoch
                end
            end
        end
        push!(code.args, quote
            function $step(p::ScheduledPolicy, $key::Int, $prior, $problem)::$(c.result)
                $expression
            end
            function $method(p::ScheduledPolicy, stop::Int)::$(c.result)
                value = zero($(c.result))
                failure = nothing
                begin_at = min($start,stop)
                $resume
                for index in begin_at:stop
                    try
                        value = $step(p,index,value,failure)
                        failure = nothing
                    catch err
                        err isa Union{InterruptException,OutOfMemoryError,StackOverflowError} && rethrow()
                        failure = err
                    end
                end
                $save
                isnothing(failure) || throw(failure)
                return value
            end
        end)
        ordinals[c.name] = method
    end

    # A generic selector (e.g. a fund index) remains a direct pure call,
    # even if the caller's schedule instance has bound it to an integer.
    # Inspect the lowered arguments: locals are still symbols, whereas a
    # reference is qualified through p.assumptions. Shifted reads bypass
    # the current-month slot. Nested pure calls use their own logical t.
    function replay_read(callee, method, params)
        direct = Expr(:call, method, :p, params...)
        first(params) === :t || return direct
        selectors = Int[]
        selector_guards = Expr[]
        for arg in params[2:end]
            if arg isa Int
                push!(selectors,arg)
            elseif Meta.isexpr(arg,:.,2) && arg.args[1] == :(p.assumptions) &&
                    arg.args[2] isa QuoteNode
                value = get(all_refs,arg.args[2].value,nothing)
                value isa Int || return direct
                push!(selectors,value)
                # If a replacement book changes an enum, avoid aliasing
                # with another call that had the same key at generation.
                push!(selector_guards,:($arg === $value))
            else
                return direct
            end
        end
        field = NativeCells.BANKS[findfirst(==(defs[callee].result),NativeCells.SCALARS)]
        slot = get!(month_cached,Instance(callee,Tuple(selectors))) do
            counts[field] += 1
        end
        cached = :(replay_month($method,p,p.$field,$slot,$(params...)))
        isempty(selector_guards) && return cached
        valid = reduce((a,b) -> :($a && $b), selector_guards)
        return :($valid ? $cached : $direct)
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
            target_method = leaf(callee)
            params = map(rewrite,args)
            if replay && is_timed(def) && is_timed(defs[callee]) &&
                    replay_raises(defs,callee,month_raises)
                return replay_read(callee, target_method, params)
            end
            return Expr(:call, target_method, :p, params...)
        end
        bound = emit_step_body(def, def.body, all_refs, refs, replace_call)
        args = [:($arg::Int) for arg in def.keys]
        method = leaf_name(name)
        leaves[name] = :(function $method(p::ScheduledPolicy, $(args...))::$(def.result)
            $bound
        end)
        handover && (leaves[name] = :(@inline $(leaves[name])))
        push!(code.args, leaves[name])
        delete!(active, name)
        return method
    end

    # Restrict prebinding to simple expressions of numeric assumptions.
    # No indexed data, clock argument, unreviewed call or conditional is
    # evaluated early. Invalid math re-enters the original checked path.
    function math_cost(expr)
        expr isa Number && return false
        expr isa Symbol && expr in refs && return false
        Meta.isexpr(expr, :call) || return nothing
        op, args... = expr.args
        if isempty(args) && haskey(defs, op) && isempty(defs[op].keys) && pure(op)
            return math_cost(single_return(defs[op]))
        end
        op in (:+, :-, :*, :/, :^, :exp, :log, :expm1, :log1p) || return nothing
        costs = map(math_cost, args)
        any(isnothing, costs) && return nothing
        return op in (:^, :exp, :log, :expm1, :log1p) || any(costs)
    end
    # Recognize simple policy data getters, arithmetic and validation. No
    # mutable or opaque helper calls and no other dynamic keys are admitted.
    function policy_expression(expr)
        expr isa Union{Number,Symbol,QuoteNode,LineNumberNode,AbstractString} && return true
        expr isa Expr || return false
        if expr.head === :call
            op, args... = expr.args
            if isempty(args) && haskey(defs, op) && isempty(defs[op].keys) && pure(op)
                return policy_expression(single_return(defs[op]))
            end
            op in (:+, :-, :*, :/, :max, :min, :trunc, :Float64, :Int, :(<), :(>),
                   :(==), :(>=), :(<=), :throw, :ErrorException, :string) || return false
        elseif expr.head === :(=)
            first(expr.args) isa Symbol || return false
        elseif expr.head ∉ (:ref, :., :return, :block, :if, :||, :&&, :string)
            return false
        end
        return all(policy_expression, expr.args)
    end
    keyed_inputs = Dict{Symbol,Int}()
    bindings = Expr[]
    prebound = Dict{Symbol,Symbol}()
    position_slots = Dict{SelectedKey,Int}()
    count_slots = Dict{Symbol,Int}()

    function body(node, visiting, inputs=Tuple{Symbol,Symbol}[])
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
                if pure(callee)
                    read = Expr(:call, leaf(callee), :p, map(rewrite, args)...)
                    # Only use validated inputs from within the tick kernels.
                    # Ordinary leaves remain intact, including those invoked
                    # while validating this policy or selecting its keys.
                    if validated_inputs && !visiting
                        if callee === :proj_len && isempty(args)
                            return :(p.integers.values[$horizon_slot])
                        elseif isempty(args) && haskey(count_slots, callee)
                            slot = count_slots[callee]
                            count_read = :(p.integers.values[$slot] >= 0 ? p.integers.values[$slot] : $read)
                            if !isnothing(dense) && isempty(nonmonth_stack) && callee === dense.domain.count
                                return :($primitive ? $(length(dense.ids)) : $count_read)
                            end
                            return count_read
                        elseif length(args) == 1 && only(args) isa Symbol
                            index = only(args)
                            range = get(environment, index, nothing)
                            if range isa PositionRange
                                slot = get(position_slots, SelectedKey(range.count, callee), 0)
                                # Only an unmodified induction variable from
                                # 0:count()-1 can reach this specialization.
                                if slot > 0
                                    validated = :(0 <= $index < p.integers.values[$slot] ?
                                        p.integers.values[$slot + 1 + $index] : $read)
                                    if !isnothing(dense) && isempty(nonmonth_stack) && slot == dense.slot
                                        return :($primitive ? $(QuoteNode(dense.ids))[$index + 1] : $validated)
                                    end
                                    return validated
                                end
                            end
                        end
                    end
                    if replay && !visiting && isempty(nonmonth_stack) && isempty(args) && isempty(consumer.keys)
                        push!(policy_constants,callee)
                        record = Symbol("#policy_constants")
                        field = Symbol("#constant_",callee)
                        return :($primitive ? $record.$field : $read)
                    end
                    if !replay && finish && !visiting && isempty(nonmonth_stack) && length(args) == 1 &&
                            only(args) isa Symbol && consumer.result === :Float64 &&
                            (haskey(activations, node) ||
                             get(environment, only(args), nothing) isa SelectedKey) &&
                            policy_expression(consumer.body)
                        base = get!(keyed_inputs, callee) do
                            start = counts[:reals] + 1
                            counts[:reals] += NativeCells.COMPACT_KEY_COUNT
                            start
                        end
                        return :($primitive ? policy_input(p, $(leaf(callee)), $base, $(read.args[3])) : $read)
                    end
                    if !replay && !visiting && isempty(nonmonth_stack) && isempty(args) && isempty(consumer.keys) &&
                            ((hoist_math && math_cost(single_return(consumer)) === true) ||
                             (finish && consumer.result === :Int &&
                              Meta.isexpr(single_return(consumer), :call) &&
                              first(single_return(consumer).args) in (:max, :min) &&
                              policy_expression(single_return(consumer))))
                        local_name = get!(prebound, callee) do
                            name = Symbol("#scheduled_invariant_", length(bindings) + 1)
                            push!(bindings, :($name = $read))
                            name
                        end
                        input = (local_name, consumer.result)
                        input in inputs || push!(inputs, input)
                        return :($primitive ? $local_name : $read)
                    end
                    return read
                end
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
            if replay && fixed_keys && pure(callee) && replay_raises(defs,callee,month_raises)
                method = leaf(callee)
                params = map(rewrite,args)
                if visiting || first(args) !== :t || !isempty(nonmonth_stack)
                    return Expr(:call,method,:p,params...)
                end
                return replay_read(callee, method, params)
            end
            if (isnothing(offsets) || !fixed_keys || (replay && offsets[2] > 0)) && pure(callee)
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
            visiting && (checked || !fixed_keys) && (dynamic[] = true)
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
                # The checked branch still dispatches over the full domain.
                # For a validated short vector keep only live scalar choices
                # in the primitive branch, in original position order.
                narrow = !visiting && !isnothing(dense) && domain == dense.domain &&
                         isempty(nonmonth_stack) && !checked && first(args) === :t
                key = gensym(:key)
                choice = :(throw(BoundsError()))
                direct_choice = :(throw(BoundsError()))
                for k in 0:(NativeCells.COMPACT_KEY_COUNT - 1)
                    fixed = Any[args...]
                    fixed[index] = k
                    condition = isnothing(domain) ? nothing : (domain, k)
                    value = replace_call(callee, fixed, rewrite, environment, condition)
                    visiting || (choice = :($key === $k ? $value : $choice))
                    if narrow && k in dense.ids
                        direct_choice = :($key === $k ? $value : $direct_choice)
                    end
                end
                visiting && return :(nothing)
                if narrow
                    scalar_selectors[] += 1
                    return :(let $key = $selector; $primitive ? $direct_choice : $choice; end)
                end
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
                push!(tagged, target)
                push!(stored, target)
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
            # Derive register age in execution ticks, not calendar months.
            # Only exact clock syntax can omit evaluation of the argument.
            # Generated helpers and selected fanouts retain checked storage.
            # A local is available only on the same execution tick, when
            # every producer window covers the entire consumer window.
            # After the policy gate every live keyed producer is unconditional.
            # Only selected keys with a covering phase can be passed directly.
            # The false specialization ignores all local arguments.
            dense_live = !isnothing(dense) && target ∉ dense.skip && node ∉ dense.skip
            if !isnothing(dense) && !isnothing(selection) && first(selection) == dense.domain &&
                    isempty(nonmonth_stack) && month === :t && first(args) === :t &&
                    last(selection) ∉ dense.ids
                return :(read_step(p.$(slot.field), $(slot_index(slot, :t)), t, p.epoch, $(QuoteNode(callee))))
            end
            if short_lags && isempty(nonmonth_stack) && isnothing(selection) &&
                    limits.delays[target] == 0 && (!haskey(activations, target) || dense_live) &&
                    offsets[1] == offsets[2] &&
                    (!finish || limits.tail[target] >= limits.tail[node] + offsets[1]) &&
                    (month === :t || month == :(t - 1) || month == :(t + 1))
                age = limits.delays[node] - offsets[1]
                if age == 1 || (age == 0 && month !== :t)
                    local_name = schedule_register(identifiers[target], age)
                    input = (local_name, consumer.result)
                    input in inputs || push!(inputs, input)
                    ages[target] = max(get(ages, target, 0), age)
                    # Preserve a demanded negative history error at entry.
                    return :($primitive && $month >= 0 ? $local_name :
                        read_step(p.$(slot.field), $(slot_index(slot, month)), $month,
                                  p.epoch, $(QuoteNode(callee))))
                end
            end
            if compact && isempty(nonmonth_stack) && month === :t &&
                    (isnothing(selection) || (dense_live && first(selection) == dense.domain &&
                     last(selection) in dense.ids && first(args) === :t)) &&
                    limits.delays[node] == limits.delays[target] &&
                    limits.tail[node] <= limits.tail[target] &&
                    (dense_live || !haskey(activations, target) ||
                     get(activations, node, nothing) == activations[target])
                local_name = schedule_register(identifiers[target], 0)
                input = (local_name, consumer.result)
                input in inputs || push!(inputs, input)
                return :($primitive ? $local_name :
                    read_step(p.$(slot.field), $(slot_index(slot, :t)), t, p.epoch, $(QuoteNode(callee))))
            end
            if handover && !compact && isempty(nonmonth_stack) && isnothing(selection) &&
                    (month === :t || month == :(t - 1) || month == :(t - 2)) && offsets[1] == offsets[2]
                age = limits.delays[node] - limits.delays[target] - offsets[1]
                if 0 <= age <= 2
                    local_name = schedule_register(identifiers[target], age)
                    input = (local_name, consumer.result)
                    input in inputs || push!(inputs, input)
                    ages[target] = max(get(ages, target, 0), age)
                    return checked_local(local_name, slot, month, callee)
                end
            end
            push!(stored, target)
            checked_read = :(read_step(p.$(slot.field), $(slot_index(slot, month)),
                                       $month, p.epoch, $(QuoteNode(callee))))
            # Exact offsets are available by temporal_schedule's topological
            # order, slot depth and both endpoints of the producer window.
            # A selected key activates its own bit, including full masks.
            if finish && isempty(nonmonth_stack) && offsets[1] == offsets[2] &&
                    (month === :t || month == :(t - 1) || month == :(t + 1)) &&
                    limits.tail[target] >= limits.tail[node] + offsets[1] &&
                    (!haskey(activations, target) || !isnothing(selection) ||
                     get(activations, node, nothing) == activations[target])
                return :($primitive && $month >= 0 ?
                    p.$(slot.field).values[$(slot_index(slot, month))] : $checked_read)
            end
            push!(tagged, target)
            return checked_read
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
    limits = temporal_schedule(graph, roots; trim_delayed=replay)
    for (id, node) in enumerate(limits.ordered)
        identifiers[node] = id
        result = defs[node.name].result
        field = NativeCells.BANKS[findfirst(==(result), NativeCells.SCALARS)]
        size = nextpow(2, limits.depth[node] + 1)
        slots[node] = (; field, offset=counts[field] + 1, length=size)
        counts[field] += size
    end
    for key in sort!(collect(keys(anchored)); by=key -> (key[1].name, key[1].keys, key[2]))
        push!(stored, key[1])
        push!(tagged, key[1])
        field = slots[key[1]].field
        counts[field] += 1
        anchored[key] = (; field, offset=counts[field], length=1)
    end
    # Disjoint from all temporal slots. Retries reuse the same row and
    # input book, so these slots survive checked replay and are overwritten
    # at the beginning of every new policy, independently of epoch rollover.
    horizon_slot = counts[:integers] + 1
    validated_inputs && (counts[:integers] += 1)
    function reserve_positions(domain)
        slot = counts[:integers] + 1
        counts[:integers] += 1 + NativeCells.COMPACT_KEY_COUNT
        position_slots[domain] = slot
        count_slots[domain.count] = slot
        return slot
    end
    dependencies = Dict{Instance,Dict{SelectedKey,UInt64}}()
    initialize_keys, activations = key_guards(roots, anchored, fixed_reads, selected_reads, leaf,
                                             validated_inputs ? reserve_positions : nothing, dependencies)
    if specialize && length(position_slots) == 1
        candidate_domain, pos_slot = only(position_slots)
        if policy_expression(defs[candidate_domain.count].body) && policy_expression(defs[candidate_domain.lookup].body)
            ids = dense_candidate(data, assumptions, candidate_domain, leaves, leaf_name)
            if !isnothing(ids)
                bits = foldl(|, (UInt64(1) << k for k in ids))
                skip = Set(node for (node, needs) in dependencies if iszero(needs[candidate_domain] & bits))
                dense = (; domain=candidate_domain, ids, bits, slot=pos_slot, skip)
            end
        end
    end
    compact = wide || (handover && isdefined(@__MODULE__, :POC7_COMPACT) &&
        getfield(@__MODULE__, :POC7_COMPACT) === true && !dynamic[] &&
        isempty(anchored) && isempty(activations) &&
        all(n -> limits.delays[n] == 0 && limits.tail[n] == 0, limits.ordered))
    signatures = Vector{Tuple{Symbol,Symbol}}[]
    phases = NamedTuple[]
    initial = Expr[]
    steps = Expr[]
    for (id,node) in enumerate(limits.ordered)
        def = defs[node.name]
        slot = slots[node]
        name = Symbol(:scheduled_step_, id)
        inputs = Tuple{Symbol,Symbol}[]
        expression, keys = body(node, false, inputs)
        if reuse_intervals && memo_scan!(def, expression, defs, slots, stored, tagged,
                                         activations, counts, primitive)
            interval_sites += 1
        end
        parameters = if compact
            push!(signatures, inputs)
            [:($primitive::Bool); [:($arg::$kind) for (arg,kind) in inputs]]
        else
            [:($arg::TickValue{$kind}) for (arg,kind) in inputs]
        end
        replay && insert!(parameters, 2, :($(Symbol("#policy_constants"))::Any))
        method = :(function $name(p::ScheduledPolicy, t::Int, $(parameters...))::$(def.result)
            $(keys...)
            $expression
        end)
        inline_step = handover && (!haskey(activations, node) || (!isnothing(dense) && node ∉ dense.skip))
        push!(code.args, inline_step ? :(@inline $method) : method)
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
        if handover
            push!(phases, (; node, id, result=def.result, slot, name, args=first.(inputs),
                            delay, tail, activation, stores))
            continue
        end
        push!(steps, quote
            t = tick - $delay
            if 0 <= t < horizon + $tail && $activation
                write_step!($name, p, p.$(slot.field), $(slot_index(slot, :t)), t)
                $(stores...)
            end
        end)
    end
    handover && !compact && native_steps!(initial, steps, phases, stored, ages)
    for (node,(field,column)) in zip(roots, targets)
        compact && break
        slot = slots[node]
        delay = limits.delays[node]
        output = handover ? checked_local(schedule_register(identifiers[node], 0), slot, :t, node.name) :
            :(read_step(p.$(slot.field), $(slot_index(slot, :t)), t, p.epoch, $(QuoteNode(node.name))))
        push!(steps, quote
            t = tick - $delay
            if 0 <= t < horizon
                @inbounds $field[t + 1, $column, i] = $output
            end
        end)
    end
    flush = maximum(node -> limits.delays[node] + limits.tail[node], limits.ordered; init=0)
    proj_len = leaf(:proj_len)
    point_id = leaf(:point_id)
    validated_inputs && push!(initial, :(p.integers.values[$horizon_slot] = horizon))
    replay && replay_constants!(code, defs, leaves, leaf_name, policy_constants)
    guards = validated_inputs ? direct_guards(phases, identifiers, defs, roots, stored, ages, pure, finish) :
                               Dict{Int,Symbol}()
    projection = if compact
        compact_steps!(code, phases, stored, roots, targets, identifiers, slots, signatures,
                       initialize_keys, flush, ages, bindings, guards, finish, tagged, interior, dense, replay)
    else
        :(for tick in 0:(horizon + $flush - 1)
            $(steps...)
        end)
    end
    push!(code.args, :(function report!(p::ScheduledPolicy, values, discrete, ids, i, row)
        reset_schedule!(p, row)
        horizon = $proj_len(p)
        0 <= horizon <= size(values, 1) || error("invalid projection length $horizon")
        ids[i] = $point_id(p)
        $(initialize_keys...)
        $(initial...)
        $projection
        return nothing
    end))
    plan = [(node, limits.delays[node], limits.tail[node], limits.depth[node], slots[node], graph[node])
            for node in limits.ordered]
    push!(code.args, :(const SCHEDULE_PLAN = $(QuoteNode(plan))))
    if handover
        counts[:powers] = 0
        if replay
            push!(code.args, :(const SCHEDULE_REPLAY = true))
            push!(code.args, :(const REPLAY_PREFIXES = $(QuoteNode(Tuple(prefixes)))))
            push!(code.args, :(const REPLAY_STABLE = $(QuoteNode(Tuple(rewrite_sites)))))
            sites = sort!(collect(Base.keys(month_cached)); by=n -> (n.name,n.keys))
            push!(code.args, :(const REPLAY_MONTH_CACHED = $(QuoteNode(Tuple(sites)))))
        else
            cache_powers!(code, counts)
        end
        storage = [(id=phase.id, inputs=length(phase.args), ring=phase.node in stored,
                    lag=get(ages, phase.node, 0)) for phase in phases]
        push!(code.args, :(const SCHEDULE_STORAGE = $(QuoteNode(storage))))
        push!(code.args, :(const SCHEDULE_COMPACT = $compact))
        push!(code.args, :(const SCHEDULE_WIDE = $wide))
        if turbo
            push!(code.args, :(const SCHEDULE_TURBO = true))
            specialize && push!(code.args, :(const DENSE_SELECTORS = $(scalar_selectors[])))
            finish && push!(code.args, :(const POLICY_INPUTS = $(length(keyed_inputs))))
            finish && push!(code.args, :(const DIRECT_FLUSH = $flush))
            reuse_intervals && push!(code.args, :(const INTERVAL_SITES = $interval_sites))
            finish && push!(code.args, :(const UNTAGGED_RINGS = $(length(setdiff(stored, tagged)))))
            validated_inputs && push!(code.args, :(const GUARDED_INPUTS = $(length(guards))))
            validated_inputs && push!(code.args, :(const VALIDATED_KEY_LISTS = $(length(position_slots))))
            push!(code.args, :(const PREBOUND_MATH = $(length(bindings))))
        end
        Core.eval(m, :(const TickValue = $TickValue))
        Core.eval(m, :(const scheduled_power = $scheduled_power))
    end
    finish && Core.eval(m, :(const policy_input = $policy_input))
    interval_sites > 0 && Core.eval(m, :(const interval_any = $interval_any))
    Core.eval(m, :(const ScheduledPolicy = $ScheduledPolicy))
    Core.eval(m, :(const read_step = $read_step))
    Core.eval(m, :(const compact_mask = $compact_mask))
    Core.eval(m, :(const write_step! = $write_step!))
    Core.eval(m, :(const reset_schedule! = $reset_schedule!))
    Core.eval(m, :(const copy_step! = $copy_step!))
    return code, () -> ScheduledPolicy(data, assumptions, counts)
end
