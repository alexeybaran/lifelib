# The kernels compiled for sm_86 without a device: GPUCompiler (through CUDA.jl's compiler configuration with an
# explicit arch, so no driver is queried) to LLVM IR and PTX, then CUDA's ptxas (from the CUDA_Compiler_jll
# artifact) to a cubin with --verbose: registers, stack frame, spills.
module PTX

using CUDA
const CC = isdefined(CUDA, :CUDACore) ? CUDA.CUDACore : CUDA
const GPUC = CC.GPUCompiler

dvec(T) = CuDeviceArray{T,1,CUDA.AS.Global}

function kernel_types(M, GM, GPUm, shipped)
    ctxT = Main.RT.Ctx{dvec(Float32),dvec(Float64),dvec(Int64)}
    Tuple{typeof(M),ctxT,Int,Int,Int,dvec(Float64),dvec(Float64),dvec(Int64),dvec(Int64),Val{GM.Q},Val{shipped}}
end

function job_for(f, tt, name)
    cfg = CC._compiler_config(nothing; arch = v"8.6", name = name)
    return GPUC.CompilerJob(GPUC.methodinstance(typeof(f), tt), cfg), cfg
end

function compile_ptx(GM, GPUm, Hostm; cubin = false, shipped = false)
    M = GPUm.gpu_model(Hostm.model_tuple(GM), GM)
    tt = kernel_types(M, GM, GPUm, shipped)
    job, cfg = job_for(GPUm.policy_kernel, tt, "policy_kernel")
    tptx = time_ns()
    asm = GPUC.JuliaContext() do ctx
        GPUC.compile(:asm, job)[1]
    end
    tptx = (time_ns() - tptx) / 1e9
    rtt = Tuple{dvec(Float64),Int,Int,dvec(Float64)}
    rjob, _ = job_for(GPUm.reduce_kernel, rtt, "reduce_kernel")
    rasm = GPUC.JuliaContext() do ctx
        GPUC.compile(:asm, rjob)[1]
    end
    # contraction: a probe kernel a*b + c (both precisions) compiled the same way must give mul.rn + add.rn,
    # and the model kernel's PTX must hold no mul/add/sub without a rounding modifier (which ptxas could fuse);
    # fma.rn instructions that remain come from libdevice's maths (pow, exp, log)
    probe(a, b, c, o) = (@inbounds o[1] = a * b + c; nothing)
    pr = String[]
    for T in (Float32, Float64)
        pj, _ = job_for(probe, Tuple{T,T,T,dvec(T)}, "probe")
        pa = GPUC.JuliaContext() do ctx
            GPUC.compile(:asm, pj)[1]
        end
        push!(pr, "$T: " * (occursin("fma", pa) ? "fma" : "mul.rn+add.rn"))
    end
    lines = split(asm, '\n')
    fusable = count(l -> occursin(r"^\s*(mul|add|sub)\.f(32|64)\s", l), lines)
    info = Dict{String,Any}("ptx_bytes" => sizeof(asm) + sizeof(rasm),
                            "ptx_version" => string(cfg.params.ptx), "probe" => join(pr, ", "),
                            "fusable" => fusable, "ptx_fma" => count(l -> occursin("fma.rn", l), lines),
                            "probe_fma" => any(occursin("fma", x) for x in pr), "ptx_s" => tptx)
    if cubin
        logs = String[]
        for (a, nm) in ((asm, "policy_kernel"), (rasm, "reduce_kernel"))
            p = tempname() * ".ptx"; write(p, a)
            o = tempname() * ".cubin"
            cmd = `$(CC.CUDA_Compiler.ptxas()::Cmd) --verbose --gpu-name sm_86 --output-file $o $p`
            out = IOBuffer()
            tas = time_ns()
            ok = success(pipeline(cmd; stdout = out, stderr = out))
            nm == "policy_kernel" && (info["ptxas_s"] = (time_ns() - tas) / 1e9)
            s = String(take!(out))
            ok || error("ptxas failed for $nm:\n$s")
            lines = filter(l -> occursin("Used", l) || occursin("stack frame", l), split(s, '\n'))
            push!(logs, "$nm: " * join(strip.(lines), "; ") * " ($(filesize(o)) byte cubin)")
        end
        info["ptxas"] = join(logs, " | ")
    end
    return info
end

end

# ---- nested model (DV01): the policy, item and reduce kernels for sm_86 without a device
module PTXNested
using CUDA
import ..PTX: GPUC, CC, dvec, job_for
function compile_nested(MTg, MVg, L0, GN; cubin = false)
    ctxT = Main.RT.Ctx{dvec(Float32),dvec(Float64),dvec(Int64)}
    F, I = dvec(Float64), dvec(Int64)
    jobs = [(GN.pol_kernel, Tuple{typeof(MTg),ctxT,Int,Int,F,typeof(L0.closes),typeof(L0.impq),I}, "pol_kernel"),
            (GN.item_kernel, Tuple{typeof(MVg),ctxT,Int,Int,Int,F,typeof(L0.closes),typeof(L0.curves),typeof(L0.impj),
                                   Int,Int,Int,Int,F,F,F,Int,I}, "item_kernel"),
            (GN.reduce_kernel, Tuple{F,F,Int,Int,Int,Int,Int,F,F}, "reduce_kernel")]
    logs = String[]; bytes = 0; fusable = 0; nfma = 0
    for (f, tt, nm) in jobs
        job, cfg = job_for(f, tt, nm)
        asm = GPUC.JuliaContext() do ctx
            GPUC.compile(:asm, job)[1]
        end
        bytes += sizeof(asm)
        ls = split(asm, '\n')
        fusable += count(l -> occursin(r"^\s*(mul|add|sub)\.f(32|64)\s", l), ls)
        nfma += count(l -> occursin("fma.rn", l), ls)
        if cubin
            p = tempname() * ".ptx"; write(p, asm); o = tempname() * ".cubin"
            out = IOBuffer()
            ok = success(pipeline(`$(CC.CUDA_Compiler.ptxas()::Cmd) --verbose --gpu-name sm_86 --output-file $o $p`; stdout = out, stderr = out))
            s = String(take!(out)); ok || error("ptxas failed for $nm:\n$s")
            push!(logs, "$nm: " * join(strip.(filter(l -> occursin("Used", l) || occursin("stack frame", l), split(s, '\n'))), "; "))
        end
    end
    return Dict{String,Any}("ptx_bytes" => bytes, "fusable" => fusable, "ptx_fma" => nfma, "ptxas" => join(logs, " | "))
end
end
