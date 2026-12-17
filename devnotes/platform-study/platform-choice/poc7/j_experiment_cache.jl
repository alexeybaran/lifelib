# Only the generated, synchronous batch report owns this type. Interactive
# policies retain the individual miss handlers and the full counters.
struct BatchScope end
hit!(::BatchScope) = nothing

function reject_capture(node)
    node isa Expr || return
    node.head in (Symbol("try"), Symbol("do"), Symbol("->")) && error("batch mode requires escaping exceptions")
    if node.head === :macrocall
        head = first(node.args)
        (head in (Symbol("@cell"), Symbol("@cells")) || head == GlobalRef(Core, Symbol("@doc"))) ||
            error("unreviewed macro in batch model")
    end
    foreach(reject_capture, node.args)
end

@noinline function dense_miss(body::F, p::Policy{D,A,BatchScope}, bank::Bank{T},
                              slot, state, name, keys) where {F,D,A,T}
    state == -p.epoch && throw(Cycle(name, keys))
    @inbounds bank.epochs[slot] = -p.epoch
    value = body(p, keys...)::T
    @inbounds bank.values[slot] = value
    @inbounds bank.epochs[slot] = p.epoch
    return value
end

@noinline function sparse_miss(body::F, p::Policy{D,A,BatchScope}, bank::Dict{K,Entry{T}},
                               key, name, keys) where {F,D,A,K,T}
    bank[key] = Entry(-p.epoch, zero(T))
    value = body(p, keys...)::T
    bank[key] = Entry(p.epoch, value)
    return value
end
