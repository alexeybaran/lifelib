# julia

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.002 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.302 | 3 | 0.13 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.461 | 3 | 0.11 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.002 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.324 | 3 | 0.11 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.215 | 3 | 0.13 | rel 2.3e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.004 | 3 | 0.00 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.194 | 3 | 0.14 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.004 | 3 | 0.00 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.258 | 3 | 0.13 | rel 9.5e-05 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.047 | 3 | 0.05 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 1.170 | 3 | 0.63 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 0.039 | 3 | 0.05 | rel 1.6e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 1.338 | 3 | 0.64 | rel 1.8e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.291 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.291 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.374 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.374 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.406 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.406 | PASS |

## gpu-check-cpu

- myga f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4564065 bytes; policy kernel PTX in 6.3 s, ptxas in 1.7 s) and assembled by ptxas to a cubin: policy_kernel: 624 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 248 registers, used 1 barriers, 624 bytes cumulative stack size, 544 bytes smem, 1240 bytes cmem[0], 440 byte
- myga f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (4486772 bytes; policy kernel PTX in 4.9 s, ptxas in 1.0 s) and assembled by ptxas to a cubin: policy_kernel: 496 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 211 registers, used 1 barriers, 496 bytes cumulative stack size, 288 bytes smem, 1176 bytes cmem[0] (510880 b
- ulsg f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2206718 bytes; policy kernel PTX in 2.2 s, ptxas in 0.4 s) and assembled by ptxas to a cubin: policy_kernel: 648 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 228 registers, used 1 barriers, 648 bytes cumulative stack size, 512 bytes smem, 1272 bytes cmem[0], 432 byte
- ulsg f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (2109618 bytes; policy kernel PTX in 3.3 s, ptxas in 0.2 s) and assembled by ptxas to a cubin: policy_kernel: 536 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 168 registers, used 1 barriers, 536 bytes cumulative stack size, 288 bytes smem, 1216 bytes cmem[0] (233632 b
- va f64: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (1380619 bytes; policy kernel PTX in 10.6 s, ptxas in 2.9 s) and assembled by ptxas to a cubin: policy_kernel: 1000 bytes stack frame, 100 bytes spill stores, 108 bytes spill loads; ptxas info    : Used 255 registers, used 1 barriers, 1000 bytes cumulative stack size, 672 bytes smem, 1480 bytes cmem[0], 5
- va f32: ok [{"detail": "policy and reduce kernels compiled by CUDA.jl/GPUCompiler to PTX 9.0.0 for sm_86 (1330608 bytes; policy kernel PTX in 8.2 s, ptxas in 2.0 s) and assembled by ptxas to a cubin: policy_kernel: 736 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 254 registers, used 1 barriers, 736 bytes cumulative stack size, 352 bytes smem, 1400 bytes cmem[0] (876576 b
- dv01 f64: ok [{"detail": "policy, item and reduce kernels to PTX for sm_86 (4929852 bytes), ptxas cubin: pol_kernel: 200 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 194 registers, used 0 barriers, 200 bytes cumulative stack size, 896 bytes cmem[0], 408 bytes cmem[2]; 0 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads | item_kernel: 416 bytes stack frame, 0 byt
- dv01 f32: ok [{"detail": "policy, item and reduce kernels to PTX for sm_86 (4905509 bytes), ptxas cubin: pol_kernel: 192 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 149 registers, used 0 barriers, 192 bytes cumulative stack size, 896 bytes cmem[0] | item_kernel: 400 bytes stack frame, 0 bytes spill stores, 0 bytes spill loads; ptxas info    : Used 145 registers, used 1 ba

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 7.3e-13 (PASS)
- dv01 f64 twins1050: 1.6e-11 (PASS)
- dv01 f32 shipped: 2.8e-04 (PASS)
- dv01 f32 twins1050: 2.6e-05 (PASS)

Tool chain (as its build reports it): Julia 1.13.4 (LLVM 20.1.8), JIT; FMA contraction as Julia's default: none (Julia emits no fused multiply-add without muladd/@fastmath), no fast-math
