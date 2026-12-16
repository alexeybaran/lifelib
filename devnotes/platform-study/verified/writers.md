# Shipped output repair

From `native-study`, use the README Release builds and environment. Use a fresh directory per run. Historical code comes from `d6c569c8311c1f702e93863d30e2adf5a64b228e`. Both static writers truncated on every chunk and serialized inactive lanes. They now create a stream once per repetition (including warmup), write exactly the active prefix, and check its length. Reduction paths are unchanged.

```sh
python check_chunks.py cs --out build/check-cs
"$STUDY_JULIA" julia/check_writer.jl
git show d6c569c8311c1f702e93863d30e2adf5a64b228e:devnotes/platform-study/native-study/julia/gpu_static.jl >build/prior.jl
"$STUDY_JULIA" -O1 --project=../gpu-pilot/backends/julia julia/check_va_writer.jl build/prior.jl
# Optional original CLI with CUDA.jl loaded
python check_chunks.py julia --out build/check-julia
python study.py precision --platform cs --mode fast --model va --gpu-chunk 7 \
  --inputs ../round2/va-inputs --supplement fixtures/va.json --reps 1 --out build/precision
```

* C# with .NET SDK 10.0.405, ILGPU 1.5.3, CPU accelerator. Before repair the shipped VA checker exited 1 at chunk 7 with 102,900 values. After repair 1, 4, 7, 23 and 24 all matched every byte of the reference (2,704,800 bytes). The final request was clamped to 23. `native-study/writer-results.jsonl` includes the five runs rechecked with `check_chunks.py --inspect` and the precision journal. The machine was shared. Timings are diagnostic.
* Julia 1.13.4, pinned archive SHA-256 verified. `julia/check_writer.jl` calls the actual host writer with a distinct value in each of 338,100 coordinates and stubs the history and projection. Passing the original absolute path to `gpu_static.jl` as its sole argument reproduced 823,200 bytes and assertion failure at chunk 7. After repair each of the five requests matched all 2,704,800 expected bytes. A second host regression, `julia/check_va_writer.jl`, used the real VA data, native model and generated projection, importing only the field conversion routines from the GPU driver. It disables CUDA launches with an error macro. The original host writer again failed the length requirement at chunk 7. All five fixed runs passed strict FP64, exact reference zeros and length checks against the shipped file. See `native-study/julia-writer.jsonl`. This used the CPU-only depot with pinned JSON and Julia -O1. The original CUDA.jl CLI was then run at chunk 7 on CPU. The untouched version wrote 823,200 bytes. After the repair 289,835 of 338,100 values matched exactly and all passed the strict comparison, including structural zeros. A byte comparison to the historical shipped reference failed as expected for the remaining rounding differences. Maximum absolute error was 1.183e-11 or less. See evidence/julia-cli.jsonl and evidence/julia-cli-check.json. No hardware execution was attempted.
* C# shipped precision used an alternate directory containing an untouched copy of the input and the VA supplement. Both precisions requested fast and executed static with chunk 7. FP64 matched the reference bytes and pilot discrete results. The historical FP32 shipped screens passed with no differing discrete values. Timing totals were absent on both sides and are **SKIP**. The stricter per-entry test **failed** on 79,873 FP32 values, maximum absolute error 1.6737460820149863, zero changed structural zeros. No FP32 approval.

Precision requires a compatible prepared book, reference files and original quantity order. The original pilot reads the prepared directory, while the supplement is specific to the native model. A structurally different book may require a new pilot export. Device actions now accept a single custom input directory. Standalone custom device runs retain the CPU custom-run convention of producing observations without a historical verdict. Requesting a chunk on replay exits with a usage error.

To repeat the strict per-entry comparison after the precision command above, run the following in `native-study`. An exit code of 1 indicates a numerical failure.

```sh
PYTHONPATH=../verified python - <<'PY'
import json
import numpy as np
from strict.check import compare

fp64, fp32 = [np.fromfile(f"build/precision/f{p}/cs/va/fast/va_results.bin", dtype="<f8")
              .reshape(23, 20, 735) for p in (64, 32)]
result = compare(fp64, fp32)
print(json.dumps(result))
raise SystemExit(result["status"] != "PASS")
PY
```
