# julia

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 3.177 | 6.70 |
| ulsg | ok | 2.440 | 5.44 |
| va | ok | 4.063 | 7.79 |
| dv01_25bp | ok | 2.995 | 6.13 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 |  | 0.200 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 |  | 0.192 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed |  | 0.214 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.001 |  |  |  |  /  |  |  |  |  | rel 6.7e-03 / - |
| ulsg | shipped | 9 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 |  | 0.164 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 |  | 0.140 |  |  |  /  |  |  |  |  | rel 4.9e-04 / - |
| ulsg | timing | 9000 | mixed |  | 0.153 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.004 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.004 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 |  | 0.234 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 |  | 0.266 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.044 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.039 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 |  | 0.958 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 |  | 0.987 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

## Precision test (f32 and mixed; backends/precision/precision_check.py)

| model | form | book | variant | against | worst ratio to limit | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.943 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.943 | PASS |
| myga | loop | shipped | mixed | own f64 | 0.302 | PASS |
| myga | loop | shipped | mixed | reference f64 | 0.302 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 4.820 | FAIL |
| ulsg | loop | shipped | f32 | reference f64 | 4.820 | FAIL |
| ulsg | loop | shipped | mixed | own f64 | 0.350 | PASS |
| ulsg | loop | shipped | mixed | reference f64 | 0.350 | PASS |
| va | loop | shipped | f32 | own f64 | 0.395 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.395 | PASS |
| dv01_25bp | loop | shipped | f32 | own f64 | 0.132 | PASS |
| dv01_25bp | loop | shipped | f32 | reference f64 | 0.132 | PASS |
| dv01_25bp | loop | twins1050 | f32 | own f64 | 0.018 | PASS |
| dv01_25bp | loop | twins1050 | f32 | reference f64 | 0.018 | PASS |

## DV01 device-order totals from the checks without a GPU

| model | precision | book | total DV01 at time 0, relative to index order | limit | result |
|---|---|---|---|---|---|
| dv01_25bp | f64 | shipped | 1.9e-14 | 0.005 | PASS |
| dv01_25bp | f64 | twins1050 | 1.5e-12 | 0.005 | PASS |
| dv01_25bp | f32 | shipped | 0.0e+00 | 0.005 | PASS |
| dv01_25bp | f32 | twins1050 | 0.0e+00 | 0.005 | PASS |

## Checks without a GPU

- myga f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4427866 bytes; policy kernel PTX in 3.2 s, ptxas in 1.0 s) and assembled by ptxas to a cubin: policy_kernel: 624 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 225 registers, used 1 barriers, 624 bytes cumulative stack size, 544 bytes smem, 1240 bytes cmem[0], 256 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (496480 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- myga f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4460094 bytes; policy kernel PTX in 3.5 s, ptxas in 0.5 s) and assembled by ptxas to a cubin: policy_kernel: 624 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 198 registers, used 1 barriers, 624 bytes cumulative stack size, 544 bytes smem, 1240 bytes cmem[0] (498976 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 registers, used 0 barriers, 448 bytes cmem[0] (16040 byte cubin)", "ok": true, "what
- myga mixed: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4467402 bytes; policy kernel PTX in 2.8 s, ptxas in 0.6 s) and assembled by ptxas to a cubin: policy_kernel: 624 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 204 registers, used 1 barriers, 624 bytes cumulative stack size, 544 bytes smem, 1240 bytes cmem[0], 184 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (504672 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- ulsg f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2212260 bytes; policy kernel PTX in 2.1 s, ptxas in 0.3 s) and assembled by ptxas to a cubin: policy_kernel: 648 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 226 registers, used 1 barriers, 648 bytes cumulative stack size, 512 bytes smem, 1272 bytes cmem[0], 248 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (261344 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- ulsg f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2222292 bytes; policy kernel PTX in 1.8 s, ptxas in 0.3 s) and assembled by ptxas to a cubin: policy_kernel: 648 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 180 registers, used 1 barriers, 648 bytes cumulative stack size, 512 bytes smem, 1272 bytes cmem[0] (267296 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 registers, used 0 barriers, 448 bytes cmem[0] (16040 byte cubin)", "ok": true, "what
- ulsg mixed: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2230655 bytes; policy kernel PTX in 2.3 s, ptxas in 0.3 s) and assembled by ptxas to a cubin: policy_kernel: 648 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 180 registers, used 1 barriers, 648 bytes cumulative stack size, 512 bytes smem, 1272 bytes cmem[0], 176 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (273376 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- va f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (1300305 bytes; policy kernel PTX in 7.7 s, ptxas in 2.8 s) and assembled by ptxas to a cubin: policy_kernel: 1000 bytes stack frame, 104 bytes spill stores, 112 bytes spill loads; ptxas info    : Used 255 registers, used 1 barriers, 1000 bytes cumulative stack size, 672 bytes smem, 1480 bytes cmem[0], 336 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (872288 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Use
- va f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (1286200 bytes; policy kernel PTX in 6.4 s, ptxas in 2.7 s) and assembled by ptxas to a cubin: policy_kernel: 896 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 254 registers, used 1 barriers, 896 bytes cumulative stack size, 672 bytes smem, 1480 bytes cmem[0] (834080 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 registers, used 0 barriers, 448 bytes cmem[0] (16040 byte cubin)", "ok": true, "what
- dv01_25bp f64: ok [{"detail": "policy, item and reduce kernels to PTX for sm_86 (4640211 bytes), ptxas cubin: pol_kernel: 200 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 174 registers, used 0 barriers, 200 bytes cumulative stack size, 896 bytes cmem[0], 224 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | item_kernel: 416 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 232 registers, used 1 barriers, 416 bytes cumulative stack size, 96 bytes smem, 1240 bytes cmem[0], 256 bytes cmem[2]; 0 bytes stack frame, 0
- dv01_25bp f32: ok [{"detail": "policy, item and reduce kernels to PTX for sm_86 (4739125 bytes), ptxas cubin: pol_kernel: 200 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 128 registers, used 0 barriers, 200 bytes cumulative stack size, 896 bytes cmem[0] | item_kernel: 416 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 144 registers, used 1 barriers, 416 bytes cumulative stack size, 96 bytes smem, 1240 bytes cmem[0], 8 bytes cmem[2] | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 40 reg
