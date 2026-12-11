# Assembled back ends

| platform | source | commit |
|---|---|---|
| julia | toolkit pilot/julia:pilot/julia/gpu-backend/julia | 6c7a67c2 |
| rust | toolkit pilot/rust:pilot/rust/gpu-backend/rust | 59e08ce6 |
| dotnet | toolkit pilot/dotnet:pilot/dotnet/gpu-backend/dotnet | eb7fc26d |
| codon | toolkit pilot/codon:pilot/codon/gpu-backend/codon | a0571511 |
| mojo | toolkit pilot/mojo:pilot/mojo/gpu-backend/mojo | e3c646ed (replaced on the laptop; was 6f81a68f) |
| cpp | toolkit pilot/incumbent:pilot/incumbent/gpu-backend/cpp | 9f78315a |
| python | toolkit pilot/incumbent:pilot/incumbent/gpu-backend/python | 9f78315a |
| jax | lifelib claude/gpu-backend-jax | c53abca |

## Changed on the laptop

- julia: changed on the laptop, see FIXES-LAPTOP.md (fix 3: src/gpu_nested.jl, launch_all!: DV01 net_cf partials zeroed per chunk)
- mojo: changed on the laptop, see FIXES-LAPTOP.md (fix 4: replaced by toolkit pilot/mojo e3c646ed (coordinator), was 6f81a68f; then drv/dv01_gpu.mojo, gpu(): the host lists kept alive through report(); the old copy is kept outside the repository, its failing GPU outputs in results-laptop/before-fixes/fix4-mojo; fix 7: adapter.py gpu_fp(): GPU builds with --fp-mode contract=off for every model, PILOT_GPU_CONTRACT=fast for the old behaviour; drv/gpu_main.mojo: host_err kept alive through the error summary)
