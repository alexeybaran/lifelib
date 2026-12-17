using Test
include(joinpath(ARGS[1], "main.jl"))

# Every example is deliberately small enough to observe traversal order.
if ARGS[2] == "recursive"
    for file in ARGS[3:end]
        NativeCells.reject_capture(Meta.parseall(read(file, String)))
    end
    @test_throws ErrorException NativeCells.reject_capture(:(try f() catch; 0 end))
    const queries = Ref(0)
    const fault = Ref(:none)
    point_id(p) = p.row + 1
    proj_len(p) = 2
    function compute(p, t)
        queries[] += 1
        fault[] === :cycle && return sample(p, t)
        fault[] === :throw && throw(DivideError())
        return Float64(10 * p.row + t)
    end
    function sample(p, t)
        NativeCells.dense(compute, p, p.reals, t + 1, :sample, t)
    end
    function keyed(p, t)
        NativeCells.sparse(compute, p, p.other_reals, (1,t,0,0), :keyed, t)
    end
    Core.eval(Main, make_report(Main, [["keyed"], ["sample"]], []))
    policy = NativeCells.Policy(nothing, nothing, 0, (0,0,0), (1,0,0), 2;
                                counters=NativeCells.BatchScope())
    buf = zeros(3, 2, 1)
    args = (policy, buf, zeros(Int, 3, 0, 1), zeros(Int, 1), 1)
    fault[] = :throw
    @test_throws DivideError report!(args..., 0)
    @test isempty(policy.other_reals)
    fault[] = :cycle
    @test_throws NativeCells.Cycle report!(args..., 0)
    @test isempty(policy.other_reals)
    @test -policy.epoch ∉ policy.reals.epochs
    policy.epoch = typemax(Int32)
    fault[] = :none
    report!(args..., 1)
    @test policy.epoch == 1
    @test buf[:, :, 1] == [10 10; 11 11; 0 0]
    prior = queries[]
    @test sample(policy, 1) == 11.0
    @test sample(policy, 0) == 10.0
    @test keyed(policy, 0) == 10.0
    @test queries[] == prior
    report!(args..., 0)
    @test buf[:, :, 1] == [0 0; 1 1; 0 0]
    @test cyclic!(report!, [policy], 3, 2, 2, 3) == [10 10; 13 13; 0 0]
else
    const visits = Int[]
    const fail_at = Set{Int}()
    function tracked(id)
        push!(visits, id)
        id in fail_at && throw(DivideError())
        return Float64(id)
    end
    step1(p,t) = tracked(1)
    step2(p,t) = tracked(2)
    step3(p,t) = tracked(3)
    step4(p,t) = tracked(4)
    function emit_test()
        forward, recover, code = Expr[], Expr[], Expr[]
        for id in 1:4
            slot = (field=:reals, offset=id, length=1)
            copies = id == 2 ? [:(copy_step!(p.reals, 2, 5))] : Expr[]
            emit_guarded!(forward, recover, id, Symbol(:step,id), slot, 0, 0, copies)
        end
        emit_group!(code, forward, recover)
        return :(function test_tick!(p, tick, horizon)
            $(code...)
        end)
    end
    Core.eval(Main, emit_test())
    p = ScheduledPolicy(nothing, nothing, Dict(:reals=>5, :integers=>0, :booleans=>0))
    push!(fail_at, 2, 3)
    test_tick!(p, 0, 1)
    @test visits == [1,2,3,4]
    @test read_step(p.reals, 4, 0, p.epoch, :four) == 4.0
    for i in (2,3,5)
        @test_throws DivideError read_step(p.reals, i, 0, p.epoch, :failed)
    end
    @test_throws ErrorException read_step(p.reals, 4, -1, p.epoch, :wrongmonth)
    empty!(fail_at)
    empty!(visits)
    p.epoch = typemax(Int32)
    reset_schedule!(p, 1)
    @test isempty(p.reals.failures)
    @test_throws ErrorException read_step(p.reals, 4, 0, p.epoch, :prior)
    test_tick!(p, 1, 1)
    @test isempty(visits)
    test_tick!(p, 0, 1)
    @test visits == [1,2,3,4]
    @test read_step(p.reals, 5, 0, p.epoch, :anchored) == 2.0
end

function synthetic!(worker, output, discrete, ids, i, row)
    output[1,1,i] = Float64(row)
    if row == 1
        output[2,1,i] = 4.5
    end
end
@test cyclic!(synthetic!, [nothing], 3, 1, 2, 5) == reshape([2.0,9.0,0.0], 3, 1)
