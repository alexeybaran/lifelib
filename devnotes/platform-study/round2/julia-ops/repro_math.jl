# Round 2: which elementary-function source gives the same bits under different CPU targets and thread counts.
# Writes 3 x N float64 per source (exp, log, pow) to OUT_PREFIX.<source>.bin and prints a SHA-256 of each.
# Sources: julia (Base.exp/log/^: pure Julia, uses fused multiply-add when the CPU target has it),
#          openlibm (the C library shipped inside the Julia distribution: pinned by the Julia version),
#          system (the machine's libm.so.6: what the modelx translations call for Python's ** today).
# Usage: julia --cpu-target=TARGET -t THREADS repro_math.jl OUT_PREFIX
using SHA
const N = 1_000_000
x = [0.001 + 20.0 * ((i * 0.6180339887498949) % 1.0) for i in 1:N]
y = [-3.0 + 6.0 * ((i * 0.7548776662466927) % 1.0) for i in 1:N]
olm = Base.libm_name
f_julia(a, b) = (exp(a - 10.0), log(a), a^b)
f_olm(a, b) = (ccall((:exp, olm), Float64, (Float64,), a - 10.0), ccall((:log, olm), Float64, (Float64,), a), ccall((:pow, olm), Float64, (Float64, Float64), a, b))
f_sys(a, b) = (ccall((:exp, "libm.so.6"), Float64, (Float64,), a - 10.0), ccall((:log, "libm.so.6"), Float64, (Float64,), a), ccall((:pow, "libm.so.6"), Float64, (Float64, Float64), a, b))
for (name, f) in (("julia", f_julia), ("openlibm", f_olm), ("system", f_sys))
    out = zeros(3, N)
    Threads.@threads for i in 1:N
        @inbounds out[1, i], out[2, i], out[3, i] = f(x[i], y[i])
    end
    write(ARGS[1] * "." * name * ".bin", out)
    println(rpad(name, 9), bytes2hex(sha256(reinterpret(UInt8, vec(out))))[1:16], "  cpu=", Base.JLOptions().cpu_target == C_NULL ? "native" : unsafe_string(Base.JLOptions().cpu_target), " threads=", Threads.nthreads())
end
