using Profile
using InteractiveUtils

function profile_case(m, f, make_policy, months, q, rows, policies, output, mode, identity)
    mkpath(output)
    workers = [make_policy() for _ in 1:Threads.nthreads()]
    args = (f, workers, months, q, rows, policies)
    warmup = @timed cyclic!(args...)
    warm = @timed cyclic!(args...)
    all(isfinite, warm.value) && warm.value == warmup.value || error("unstable profile run")
    Profile.clear()
    Profile.init(delay=0.00015)
    Profile.@profile cyclic!(args...)
    open(joinpath(output, "profile.txt"), "w") do io
        Profile.print(io; format=:flat, C=true, sortedby=:count)
    end
    open(joinpath(output, "profile-tree.txt"), "w") do io
        Profile.print(io; format=:tree, C=false, mincount=3)
    end
    println("recoveries=",first(workers).recoveries)
    policy = first(workers)
    cell = if mode == "recursive"
        getfield(m, :expenses)
    else
        step = findfirst(row -> row[1].name === :expenses, m.SCHEDULE_PLAN)
        isempty(m.SCHEDULE_PLAN) && error("empty profile graph")
        getfield(m, Symbol(:scheduled_step_, isnothing(step) ? 1 : step))
    end
    # Handover steps take typed current values in addition to the worker and month.
    extra = mode == "cpu" ? Base.unwrap_unionall(only(methods(cell)).sig).parameters[4:end] : ()
    signature = (typeof(policy), Int, extra...)
    open(joinpath(output, "native-cell.llvm"), "w") do io
        code_llvm(io, cell, signature; debuginfo=:none, optimize=true)
    end
    open(joinpath(output, "native-cell.types"), "w") do io
        code_warntype(io, cell, signature; debuginfo=:none)
    end
    open(joinpath(output, "summary.tsv"), "w") do io
        for (key,value) in pairs((; mode, identity, version=VERSION, threads=Threads.nthreads(),
                                   policies, state_bytes=Base.summarysize(policy) -
                                       Base.summarysize(policy.data) - Base.summarysize(policy.assumptions),
                                   first_seconds=warmup.time, compile_seconds=warmup.compile_time,
                                   warm_seconds=warm.time, warm_allocations_bytes=warm.bytes,
                                   warm_gc_seconds=warm.gctime))
            println(io, key, '\t', value)
        end
    end
    write(joinpath(output, "totals.bin"), warm.value)
    println(output)
end
