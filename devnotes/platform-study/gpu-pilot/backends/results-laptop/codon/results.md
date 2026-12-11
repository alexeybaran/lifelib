# codon

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f64 | 0.017 | 3 | 0.00 | pass |
| myga | gpu | shipped | 14 | 1 | f32 | 0.007 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.001 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f64 | 0.016 | 3 | 0.00 | pass |
| ulsg | gpu | shipped | 9 | 1 | f32 | 0.004 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f64 | 0.004 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f64 | 0.046 | 3 | 0.00 | pass |
| va | gpu | shipped | 23 | 1 | f32 | 0.033 | 3 | 0.00 | rel 7.6e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 0.036 | 3 | 0.04 | pass |
| dv01 | gpu | shipped | 14 | 1 | f64 | 0.019 | 3 | 0.01 | pass |
| dv01 | gpu | shipped | 14 | 1 | f32 | 0.005 | 3 | 0.00 | rel 1.6e-01 |
| myga | loop | timing | 11200 | 1 | f64 | 0.601 | 3 | 0.58 | pass |
| myga | loop | 100000 | 100000 | 8 | f64 | 0.983 | 3 | 0.92 | pass |
| myga | loop | 100000 | 100000 | 8 | f32 | 1.002 | 3 | 0.67 | rel 1.5e-05 |
| myga | loop | 100000 | 100000 | 16 | f64 | 0.675 | 3 | 0.46 | pass |
| ulsg | loop | timing | 9000 | 1 | f64 | 0.486 | 3 | 0.40 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f64 | 0.968 | 3 | 0.93 | pass |
| ulsg | loop | 100000 | 100000 | 8 | f32 | 0.978 | 3 | 0.60 | rel 2.3e-05 |
| ulsg | loop | 100000 | 100000 | 16 | f64 | 0.638 | 3 | 0.47 | pass |
| va | loop | timing | 6647 | 1 | f64 | 0.784 | 3 | 0.54 | pass |
| va | loop | 100000 | 100000 | 8 | f64 | 2.210 | 3 | 2.03 | pass |
| va | loop | 100000 | 100000 | 8 | f32 | 2.189 | 3 | 1.53 | rel 1.0e-04 |
| va | loop | 100000 | 100000 | 16 | f64 | 1.567 | 3 | 1.02 | pass |
| dv01 | loop | twins1050 | 1050 | 1 | f64 | 2.983 | 1 | 3.07 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 0.493 | 3 | 0.51 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 0.476 | 3 | 0.40 | rel 1.7e-01 |
| dv01 | loop | twins1050 | 1050 | 16 | f64 | 0.394 | 3 | 0.26 | pass |
| myga | gpu | 100000 | 100000 | 1 | f64 | 0.265 | 3 | 0.25 | pass |
| myga | gpu | 1000000 | 1000000 | 1 | f64 | 2.627 | 3 | 2.53 | pass |
| myga | gpu | 100000 | 100000 | 1 | f32 | 0.064 | 3 | 0.08 | rel 1.5e-05 |
| myga | gpu | 1000000 | 1000000 | 1 | f32 | 0.650 | 3 | 0.83 | rel 1.5e-05 |
| ulsg | gpu | 100000 | 100000 | 1 | f64 | 0.242 | 3 | 0.23 | pass |
| ulsg | gpu | 1000000 | 1000000 | 1 | f64 | 2.392 | 3 | 2.28 | pass |
| ulsg | gpu | 100000 | 100000 | 1 | f32 | 0.073 | 3 | 0.07 | rel 2.4e-05 |
| ulsg | gpu | 1000000 | 1000000 | 1 | f32 | 0.725 | 3 | 0.72 | rel 2.4e-05 |
| va | gpu | 100000 | 100000 | 1 | f64 | 0.685 | 3 | 0.69 | pass |
| va | gpu | 1000000 | 1000000 | 1 | f64 | 7.047 | 1 | 6.86 | pass |
| va | gpu | 100000 | 100000 | 1 | f32 | 0.352 | 3 | 0.34 | rel 1.0e-04 |
| va | gpu | 1000000 | 1000000 | 1 | f32 | 3.409 | 1 | 3.43 | rel 1.0e-04 |
| dv01 | gpu | twins1050 | 1050 | 1 | f64 | 0.185 | 3 | 0.68 | pass |
| dv01 | gpu | 10500 | 10500 | 1 | f64 | 1.964 | 1 | 6.76 | pass |
| dv01 | gpu | twins1050 | 1050 | 1 | f32 | 0.021 | 3 | 0.04 | rel 1.8e-01 |
| dv01 | gpu | 35000 | 35000 | 1 | f32 | 0.635 | 3 | 1.25 | n/a |
| myga | loop | shipped | 14 | 1 | f32 | 0.001 | 3 | 0.00 | rel 2.2e-05 |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.001 | 3 | 0.00 | rel 1.3e-04 |
| va | loop | shipped | 23 | 1 | f32 | 0.004 | 3 | 0.00 | rel 7.6e-04 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| dv01 | loop | twins1050 | f32 | own f64 | 0.402 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.402 | PASS |
| dv01 | gpu | shipped | f32 | own f64 | 0.342 | PASS |
| dv01 | gpu | shipped | f32 | reference f64 | 0.342 | PASS |
| dv01 | gpu | twins1050 | f32 | own f64 | 0.356 | PASS |
| dv01 | gpu | twins1050 | f32 | reference f64 | 0.356 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | own f64 | 0.127 | PASS |
| myga | gpu | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | gpu | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | own f64 | 0.295 | PASS |
| va | gpu | shipped | f32 | reference f64 | 0.295 | PASS |

Tool chain (as its build reports it): {'codon': '0.20.8 (LLVM 20.1.7, X86 target only; relocatable build from the toolkit repository)', 'generator': 'gen.codon (Codon-compiled)', 'nvrtc': '13.0.88 (nvidia-cuda-nvrtc wheel, unpacked by setup.sh)', 'flags': {'codon_loop': 'build -release --fp-contract=fast (host-native target; FMA contraction on; no fast-math flags; owner R1)', 'codon_hosts_and_tools': 'build -release', 'nvrtc': '--gpu-
