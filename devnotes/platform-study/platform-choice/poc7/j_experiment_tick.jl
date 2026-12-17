# Keep each failure in the same typed slot as the original writer. Only a
# reader of that slot observes it. Never replay a completed or failed step.
@inline function write_step!(f::F, p, bank, slot, month) where F
    @inbounds bank.values[slot] = f(p, month)
    @inbounds bank.epochs[slot] = p.epoch
    @inbounds bank.months[slot] = month
    return nothing
end

function reject_step!(p, bank, slot, month, err)
    bank.failures[slot] = err
    bank.epochs[slot] = -p.epoch
    bank.months[slot] = month
    return nothing
end

function emit_group!(steps, forward, recover)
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

function emit_guarded!(forward, recover, id, name, slot, delay, tail, stores, activation=true)
    index = slot_index(slot, :t)
    push!(forward, quote
        t = tick - $delay
        if resume_at <= $id && 0 <= t < horizon + $tail && $activation
            cursor = $id
            write_step!($name, p, p.$(slot.field), $index, t)
            cursor = 0
            $(stores...)
        end
    end)
    push!(recover, quote
        if cursor == $id
            t = tick - $delay
            reject_step!(p, p.$(slot.field), $index, t, problem)
            $(stores...)
        end
    end)
end
