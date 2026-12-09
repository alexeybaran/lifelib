# An allocation problem in algebraic syntax with JuMP and the open solver HiGHS: LP, then MIP
# (minimum lot sizes), and a QP (variance penalty). Time to first solve and repeat-solve time.
# Usage: julia --project=ENV eco_jump.jl
t0 = time(); using JuMP, HiGHS; t_load = time() - t0
function allocate(yield, dur, cap, target_dur; lots=false, risk=0.0)
    n = length(yield)
    m = Model(HiGHS.Optimizer); set_silent(m)
    @variable(m, 0 <= w[1:n] <= cap)
    @constraint(m, sum(w) == 1)
    @constraint(m, target_dur - 0.25 <= sum(dur[i] * w[i] for i in 1:n) <= target_dur + 0.25)
    if lots
        @variable(m, z[1:n], Bin)
        @constraint(m, [i = 1:n], w[i] <= cap * z[i])
        @constraint(m, [i = 1:n], w[i] >= 0.02 * z[i])
        @constraint(m, sum(z) <= 12)
    end
    @objective(m, Max, sum(yield[i] * w[i] for i in 1:n) - risk * sum(dur[i]^2 * w[i]^2 for i in 1:n))
    optimize!(m)
    return objective_value(m), termination_status(m)
end
n = 200; yield = [0.02 + 0.03 * ((7i) % 97) / 97 for i in 1:n]; dur = [1 + 19 * ((13i) % 89) / 89 for i in 1:n]
t_first = @elapsed r = allocate(yield, dur, 0.1, 8.0)
t_lp = minimum(@elapsed(allocate(yield, dur, 0.1, 8.0)) for _ in 1:5)
t_mip1 = @elapsed rm = allocate(yield, dur, 0.1, 8.0; lots=true)
t_mip = minimum(@elapsed(allocate(yield, dur, 0.1, 8.0; lots=true)) for _ in 1:3)
t_qp1 = @elapsed rq = allocate(yield, dur, 0.1, 8.0; risk=0.01)
t_qp = minimum(@elapsed(allocate(yield, dur, 0.1, 8.0; risk=0.01)) for _ in 1:3)
println("JuMP+HiGHS load $(round(t_load, digits=2)) s; LP (200 assets) first solve $(round(t_first, digits=2)) s, repeat $(round(t_lp * 1e3, digits=2)) ms, $(r)")
println("MIP first $(round(t_mip1, digits=2)) s, repeat $(round(t_mip * 1e3, digits=1)) ms, $(rm); QP first $(round(t_qp1, digits=2)) s, repeat $(round(t_qp * 1e3, digits=1)) ms, $(rq)")
