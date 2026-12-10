# Check of the expm1/log1p built-ins: CPU accuracy against BigFloat, GPU kernel to PTX + cubin (sm_86, no device).
#   JULIA_DEPOT_PATH=.depot .toolchain/julia-1.13.4/bin/julia --project=. tools/check_expm1_log1p.jl src
# expm1 / log1p: CPU accuracy against BigFloat, and the GPU kernel compiled to PTX + cubin for sm_86
using CUDA
include(joinpath(ARGS[1], "runtime.jl")); using .RT
const CC = isdefined(CUDA, :CUDACore) ? CUDA.CUDACore : CUDA
const GPUC = CC.GPUCompiler
setprecision(BigFloat, 256)
for T in (Float64, Float32)
    xs = T[]; for e in -30:0.25:1.5, s in (-1, 1); x = T(s * 10.0^e); (s < 0 && x <= -1) || push!(xs, x); end
    ulp(f, g) = maximum(abs(Float64(f(x)) - Float64(T(g(big(x))))) / Float64(eps(T(g(big(x))))) for x in xs if isfinite(g(big(x))) && g(big(x)) != 0)
    println("CPU $T: expm1 max error $(round(ulp(pyexpm1, expm1), digits=2)) ulp, log1p max error $(round(ulp(pylog1p, log1p), digits=2)) ulp over $(length(xs)) points from 1e-30 to 100")
end
function k(o, x)
    i = threadIdx().x
    @inbounds o[i] = pyexpm1(x[i]) + pylog1p(x[i])
    return nothing
end
for T in (Float32, Float64)
    tt = Tuple{CuDeviceArray{T,1,CUDA.AS.Global}, CuDeviceArray{T,1,CUDA.AS.Global}}
    cfg = CC._compiler_config(nothing; arch = v"8.6", name = "k")
    job = GPUC.CompilerJob(GPUC.methodinstance(typeof(k), tt), cfg)
    asm = GPUC.JuliaContext() do ctx
        GPUC.compile(:asm, job)[1]
    end
    p = tempname() * ".ptx"; write(p, asm)
    ok = success(`$(CC.CUDA_Compiler.ptxas()::Cmd) --gpu-name sm_86 --output-file $(tempname()) $p`)
    calls = filter(l -> occursin("call", l), split(asm, '\n'))
    println("GPU $T: PTX $(sizeof(asm)) bytes, ptxas ", ok ? "ok" : "FAILED", "; has ex2/lg2 approx: ", occursin("ex2.approx", asm), "/", occursin("lg2.approx", asm))
end
