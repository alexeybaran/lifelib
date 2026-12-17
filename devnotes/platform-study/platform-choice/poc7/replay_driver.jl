# The recursive driver above this adapter comes from the pinned toolkit.
# The same report methods and revisions are used for shipped and timed work.
function replay_projection(m, refs, data, columns, product, months, policies, shipped)
    fields = REPLAY_FIELDS[product]
    # This additional per-policy CSV column is present in the editable model.
    if hasproperty(data, :tax_basis_pp_init) && :tax_basis_pp_init ∉ fields
        fields = (fields..., :tax_basis_pp_init)
    end
    all(k -> hasproperty(data, k), fields) || error("incompatible policy schema")
    count = length(data.point_id)
    all(k -> size(getproperty(data,k),1) == count, fields) || error("policy dimension")
    D = shipped ? data : select_policies(data, fields, [i % count for i in 0:policies-1])
    qs = Tuple(map(columns) do col
        cell, args... = col
        extra = Tuple(map(args) do a
            k = tryparse(Int, a)
            isnothing(k) ? Int(getproperty(refs, Symbol(a))) : k
        end)
        (getfield(m, Symbol(cell)), extra)
    end)
    run = () -> run_book(m, :Projection, refs, D, qs, policies, months,
                         Threads.nthreads(), shipped ? "shipped" : "timing")
    return run
end

function check_projection!(run, dest)
    values, created = run()
    actual = read(joinpath(dest, "values.bin"))
    reinterpret(UInt8, vec(values)) == actual || error("toolkit gather disagrees with native report")
    created > 0 || error("no projection items")
end

# Deterministic matched control partitions. Keep the archived Q x T layout,
# one scratch context per worker per pass and a worker-order reduction.
function replay_loop(f, make_policy, months, q, count, policies)
    w = Threads.nthreads()
    parts = [zeros(q, months) for _ in 1:w]
    recoveries = zeros(Int, w)
    function chunk(j)
        p = make_policy()
        sink = ReplayMonthly(parts[j])
        discrete = zeros(Int64, months, 0, 1)
        ids = zeros(Int64,1)
        for i in div(policies*(j-1),w):div(policies*j,w)-1
            f(p, sink, discrete, ids, 1, i % count)
        end
        recoveries[j] = p.recoveries
        return nothing
    end
    if w == 1
        chunk(1)
        return permutedims(only(parts)), only(recoveries)
    end
    @sync for j in 1:w
        Threads.@spawn chunk(j)
    end
    totals = zeros(months,q)
    for part in parts
        totals .+= permutedims(part)
    end
    return totals, sum(recoveries)
end

struct ReplayMonthly
    values::Matrix{Float64}
end
Base.size(out::ReplayMonthly, dim::Integer) = size(out.values, dim == 1 ? 2 : dim == 2 ? 1 : dim)
@inline function Base.setindex!(out::ReplayMonthly, x, t::Int, col::Int, i::Int)
    i == 1 || throw(BoundsError())
    out.values[col,t] += Float64(x)
end

function replay_times(run, policies, q, dest, mode, identity)
    first = @timed run()
    warm = [@timed(run()) for _ in 1:3]
    reference = first.value[1]
    all(isfinite, reference) && all(pass -> pass.value == first.value, warm) ||
        error("unstable handover totals or counters")
    mkpath(dirname(dest))
    write(dest, reference)
    recoveries = mode == "cpu" ? first.value[2] * 4 : 0
    created = mode == "recursive" ? first.value[2] : 0
    println("{\"runs_s\":[", join(map(x -> x.time, warm), ','),
            "],\"warmup_s\":", first.time, ",\"compile_s\":", first.compile_time,
            ",\"warm_allocated_bytes\":[", join(map(x -> x.bytes, warm), ','),
            "],\"policies\":", policies, ",\"columns\":", q, ",\"workers\":", Threads.nthreads(),
            ",\"driver\":\"pilot-replay\",\"recoveries\":", recoveries, ",\"items_created\":", created,
            ",\"artifact_sha256\":\"", identity, "\",\"output_sha256\":\"",
            bytes2hex(sha256(read(dest))), "\",\"flags\":0}")
end
