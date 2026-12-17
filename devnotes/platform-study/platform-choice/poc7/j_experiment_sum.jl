# This sink is passed only to cyclic!, never to the full-report verifier.
# Each output slot is emitted once per active month and policy. A padded
# slot contributes zero. Preserve the cyclic order inside each worker.
struct WorkerTotals
    partials::Array{Float64,3}
    worker::Int
end
Base.size(out::WorkerTotals, dim::Integer) = size(out.partials, dim)
@inline function Base.setindex!(out::WorkerTotals, amount, t::Int, col::Int, i::Int)
    i == 1 || throw(BoundsError())
    out.partials[t, col, out.worker] += Float64(amount)
    return out
end

# For a monthly stream, store quantities from a common tick together.
# The same logical month and column bounds apply before the final transpose.
struct MonthlyTotals
    partials::Array{Float64,3}
    worker::Int
end
Base.size(out::MonthlyTotals, dim::Integer) =
    size(out.partials, dim == 1 ? 2 : dim == 2 ? 1 : dim)
@inline function Base.setindex!(out::MonthlyTotals, amount, t::Int, col::Int, i::Int)
    i == 1 || throw(BoundsError())
    out.partials[col, t, out.worker] += Float64(amount)
    return out
end
