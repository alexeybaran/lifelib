struct MonthInstance
    key::Key
    delay::Int
    depth::Int
    tail::Int
    state::Bool
end

struct TemporalSchedule
    order::Vector{MonthInstance}
    delays::Dict{Key,Int}
    flush::Int
end

month_instance(key::Key) = Key(key.id, 0, key.b, key.c)

function temporal_schedule(model, data, assumptions, length_key, roots, months, policies)
    policy = Policy(data, assumptions, 0; months, cells=length(model.CELL_IDS))
    tails = Dict{Key,Int}()
    offsets = Dict{Tuple{Key,Key},Tuple{Int,Int}}()
    signatures = model.LOOP_SIGNATURES
    timed(k) = !isempty(signatures[k.id][2]) && first(signatures[k.id][2]) === :t
    for row in 0:policies-1
        reset!(policy, row)
        plan = record!(policy, model, length_key, roots, months)
        seen = Set{Key}()
        by_key = Dict(step.key => step for step in plan.steps)
        for step in plan.steps
            key = step.key
            timed(key) || continue
            instance = month_instance(key)
            tails[instance] = max(get(tails, instance, 0), Int(key.a) - plan.horizon + 1)
            relative_reads!(offsets, step, instance, Int(key.a), plan.reads, by_key, seen, timed)
        end
    end
    return retime(tails, offsets)
end

function relative_reads!(offsets, step, reader, month, reads, by_key, seen, timed)
    for i in step.first_read:step.last_read
        key = reads[i].key
        if timed(key)
            arc = (reader, month_instance(key))
            delta = Int(key.a) - month
            lo, hi = get(offsets, arc, (delta, delta))
            offsets[arc] = (min(lo, delta), max(hi, delta))
        elseif !(key in seen)
            push!(seen, key)
            relative_reads!(offsets, by_key[key], reader, month, reads, by_key, seen, timed)
        end
    end
end

function retime(tails, offsets)
    delays = Dict(key=>0 for key in keys(tails))
    for pass in 0:length(tails)
        changed = false
        for ((reader, target), (_, high)) in offsets
            delay = delays[target] + high
            if delay > delays[reader]
                delays[reader] = delay
                changed = true
            end
        end
        changed || break
        pass == length(tails) && error("Probe shapes have a positive temporal cycle")
    end
    before = Dict(key=>Key[] for key in keys(tails))
    graph = Dict(key=>Key[] for key in keys(tails))
    depth = Dict(key=>0 for key in keys(tails))
    for ((reader, target), (low, high)) in offsets
        difference = delays[reader] - delays[target]
        push!(graph[reader], target)
        difference == high && push!(before[reader], target)
        depth[target] = max(depth[target], difference - low)
    end
    function carries_state(key)
        seen = Set{Key}()
        function reaches(candidate)
            candidate in seen && return false
            push!(seen, candidate)
            return any(target -> target == key || reaches(target), graph[candidate])
        end
        return reaches(key)
    end
    active, ready = Set{Key}(), Set{Key}()
    order = MonthInstance[]
    function visit(key)
        key in ready && return
        key in active && error("Probe shapes disagree on same-month order at $key")
        push!(active, key)
        for dependency in sort!(before[key]; by=key_order)
            visit(dependency)
        end
        delete!(active, key)
        push!(ready, key)
        push!(order, MonthInstance(key, delays[key], depth[key], tails[key], carries_state(key)))
    end
    for key in sort!(collect(keys(tails)); by=key_order)
        visit(key)
    end
    return TemporalSchedule(order, delays, maximum(x -> x.delay + x.tail, order))
end

key_order(key) = (key.id, key.b, key.c)
