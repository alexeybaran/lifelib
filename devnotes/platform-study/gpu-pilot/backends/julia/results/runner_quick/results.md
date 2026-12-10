# julia

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 3.076 | 6.20 |
| ulsg | ok | 2.647 | 5.71 |
| va | ok | 3.669 | 6.75 |
| dv01_25bp | ok | 2.765 | 5.94 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 8 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 8 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 |  | 0.178 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | mixed |  | 0.175 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.001 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | mixed | 0.001 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 |  | 0.151 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | mixed |  | 0.130 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.004 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.004 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 |  | 0.185 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 |  | 0.182 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 0.040 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 0.037 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 |  | 0.870 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 |  | 0.772 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

## Precision test (f32 and mixed; backends/precision/precision_check.py)

| model | form | book | variant | against | worst ratio to limit | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | mixed | own f64 | 0.302 | PASS |
| myga | loop | shipped | mixed | reference f64 | 0.302 | PASS |
| ulsg | loop | shipped | mixed | own f64 | 0.350 | PASS |
| ulsg | loop | shipped | mixed | reference f64 | 0.350 | PASS |
| va | loop | shipped | f32 | own f64 | 0.395 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.395 | PASS |
| dv01_25bp | loop | shipped | f32 | own f64 | 0.132 | PASS |
| dv01_25bp | loop | shipped | f32 | reference f64 | 0.132 | PASS |
| dv01_25bp | loop | twins1050 | f32 | own f64 | 0.018 | PASS |
| dv01_25bp | loop | twins1050 | f32 | reference f64 | 0.018 | PASS |

## Checks without a GPU

- myga f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4663435 bytes; policy kernel PTX in 3.9 s, ptxas in 1.1 s) and assembled by ptxas to a cubin: policy_kernel: 624 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 225 registers, used 1 barriers, 624 bytes cumulative stack size, 544 bytes smem, 1240 bytes cmem[0], 256 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (496608 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- myga mixed: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4706040 bytes; policy kernel PTX in 2.6 s, ptxas in 0.7 s) and assembled by ptxas to a cubin: policy_kernel: 624 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 204 registers, used 1 barriers, 624 bytes cumulative stack size, 544 bytes smem, 1240 bytes cmem[0], 184 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (504800 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- ulsg f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2325348 bytes; policy kernel PTX in 1.7 s, ptxas in 0.3 s) and assembled by ptxas to a cubin: policy_kernel: 648 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 226 registers, used 1 barriers, 648 bytes cumulative stack size, 512 bytes smem, 1272 bytes cmem[0], 248 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (261472 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- ulsg mixed: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2344580 bytes; policy kernel PTX in 1.6 s, ptxas in 0.3 s) and assembled by ptxas to a cubin: policy_kernel: 648 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 180 registers, used 1 barriers, 648 bytes cumulative stack size, 512 bytes smem, 1272 bytes cmem[0], 176 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (273632 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 r
- va f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (1354369 bytes; policy kernel PTX in 5.5 s, ptxas in 2.2 s) and assembled by ptxas to a cubin: policy_kernel: 1000 bytes stack frame, 104 bytes spill stores, 112 bytes spill loads; ptxas info    : Used 255 registers, used 1 barriers, 1000 bytes cumulative stack size, 672 bytes smem, 1480 bytes cmem[0], 336 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads (872416 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Use
- va f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (1340140 bytes; policy kernel PTX in 5.5 s, ptxas in 1.8 s) and assembled by ptxas to a cubin: policy_kernel: 896 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 254 registers, used 1 barriers, 896 bytes cumulative stack size, 672 bytes smem, 1480 bytes cmem[0] (834208 byte cubin) | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 38 registers, used 0 barriers, 448 bytes cmem[0] (16168 byte cubin)", "ok": true, "what
- dv01_25bp f64: ok [{"detail": "policy, item and reduce kernels to PTX for sm_86 (4914003 bytes), ptxas cubin: pol_kernel: 200 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 174 registers, used 0 barriers, 200 bytes cumulative stack size, 896 bytes cmem[0], 224 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | item_kernel: 416 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 232 registers, used 1 barriers, 416 bytes cumulative stack size, 96 bytes smem, 1240 bytes cmem[0], 256 bytes cmem[2]; 0 bytes stack frame, 0
- dv01_25bp f32: ok [{"detail": "policy, item and reduce kernels to PTX for sm_86 (5024387 bytes), ptxas cubin: pol_kernel: 200 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 128 registers, used 0 barriers, 200 bytes cumulative stack size, 896 bytes cmem[0] | item_kernel: 416 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 144 registers, used 1 barriers, 416 bytes cumulative stack size, 96 bytes smem, 1240 bytes cmem[0], 8 bytes cmem[2] | reduce_kernel: 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 40 reg
