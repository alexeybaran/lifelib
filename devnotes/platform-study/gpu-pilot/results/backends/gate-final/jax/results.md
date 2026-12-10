# jax

## Loop and GPU runs

| model | form | book | policies | workers | precision | best s | reps | predicted pass s | check |
|---|---|---|---|---|---|---|---|---|---|
| myga | loop | shipped | 14 | 1 | f64 | 0.027 | 3 | 0.00 | pass |
| myga | loop | timing | 11200 | 8 | f64 | 0.272 | 3 | 0.44 | pass |
| myga | loop | shipped | 14 | 1 | f32 | 0.034 | 3 | 0.00 | rel 2.2e-05 |
| myga | loop | timing | 11200 | 8 | f32 | 0.323 | 3 | 0.36 | rel 1.5e-05 |
| ulsg | loop | shipped | 9 | 1 | f64 | 0.047 | 3 | 0.00 | pass |
| ulsg | loop | timing | 9000 | 8 | f64 | 0.227 | 3 | 0.50 | pass |
| ulsg | loop | shipped | 9 | 1 | f32 | 0.050 | 3 | 0.00 | rel 1.3e-04 |
| ulsg | loop | timing | 9000 | 8 | f32 | 0.258 | 3 | 0.30 | rel 2.2e-05 |
| va | loop | shipped | 23 | 1 | f64 | 0.116 | 3 | 0.03 | pass |
| va | loop | timing | 6647 | 8 | f64 | 0.722 | 3 | 1.57 | pass |
| va | loop | shipped | 23 | 1 | f32 | 0.150 | 3 | 0.02 | rel 7.6e-04 |
| va | loop | timing | 6647 | 8 | f32 | 0.897 | 3 | 1.07 | rel 1.0e-04 |
| dv01 | loop | shipped | 14 | 1 | f64 | 1.329 | 3 | 0.21 | pass |
| dv01 | loop | twins1050 | 1050 | 8 | f64 | 4.668 | 3 | 2.77 | pass |
| dv01 | loop | shipped | 14 | 1 | f32 | 1.081 | 3 | 0.18 | rel 1.2e-01 |
| dv01 | loop | twins1050 | 1050 | 8 | f32 | 3.430 | 3 | 2.27 | rel 1.7e-01 |

## Precision tests

| model | form | book | variant | against | worst ratio | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.127 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.127 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 0.129 | PASS |
| ulsg | loop | shipped | f32 | reference f64 | 0.129 | PASS |
| va | loop | shipped | f32 | own f64 | 0.295 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.295 | PASS |
| dv01 | loop | shipped | f32 | own f64 | 0.241 | PASS |
| dv01 | loop | shipped | f32 | reference f64 | 0.241 | PASS |
| dv01 | loop | twins1050 | f32 | own f64 | 0.237 | PASS |
| dv01 | loop | twins1050 | f32 | reference f64 | 0.237 | PASS |

## gpu-check-cpu

- myga f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 110880/110880 within tolerance, 55411 bit-equal, max rel diff 7.57e-14"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1408 x 8 launches: 7920/7920 within tolerance, max rel diff 1.87e-13, kernel 1.355 s, compile 7.9 s"}, {"what": "flags", "ok": true, "detail": "
- myga f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 83765/110880 within tolerance, 54971 bit-equal, max rel diff 1.27e-04"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1792 x 7 launches: 3475/7920 within tolerance, max rel diff 1.27e-04, kernel 1.485 s, compile 15.9 s"}, {"what": "flags", "ok": true, "detail": "
- ulsg f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 102195/102195 within tolerance, 86083 bit-equal, max rel diff 8.08e-12"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 9 launches: 11355/11355 within tolerance, max rel diff 1.10e-12, kernel 1.164 s, compile 9.7 s"}, {"what": "flags", "ok": true, "detail":
- ulsg f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 86133/102195 within tolerance, 81834 bit-equal, max rel diff 7.04e-04"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1408 x 7 launches: 6522/11355 within tolerance, max rel diff 8.85e-04, kernel 1.072 s, compile 10.4 s"}, {"what": "flags", "ok": true, "detail": 
- va f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 338100/338100 within tolerance, 235893 bit-equal, max rel diff 3.18e-10"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 7 launches: 14700/14700 within tolerance, max rel diff 2.91e-10, kernel 4.971 s, compile 65.1 s"}, {"what": "flags", "ok": true, "detail
- va f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 264544/338100 within tolerance, 226058 bit-equal, max rel diff 2.40e-02"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 7 launches: 4706/14700 within tolerance, max rel diff 2.40e-02, kernel 5.335 s, compile 82.2 s"}, {"what": "flags", "ok": true, "detail"
- dv01 f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, chunk 128 x 1 launches, 1.33 s, compile 10.3 s; checker: liability_pv.bin: 546 of 546 within tolerance (abs 0 + rel 1e-12); 27 bit-equal; max abs difference 6.330e-10, max relative 7.131e-14: PASS | dv01.bin: 36 of 36 within tolerance (abs 1e-06 + rel 1e-07); 6 bit-equal; max abs difference 1.048e-09, max 
- dv01 f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, chunk 128 x 1 launches, 1.03 s, compile 10.2 s; checker: liability_pv.bin: 26 of 546 within tolerance (abs 0 + rel 1e-12); 26 bit-equal; max abs difference 3.073e-01, max relative 9.346e-06: FAIL | dv01.bin: 0 of 36 within tolerance (abs 1e-06 + rel 1e-07); 0 bit-equal; max abs difference 3.776e-01, max re

## DV01 device-order totals (gpu-check-cpu)

- dv01 f64 shipped: 7.3e-13 (PASS)
- dv01 f64 twins1050: 1.5e-11 (PASS)
- dv01 f32 shipped: 3.1e-05 (PASS)
- dv01 f32 twins1050: 7.6e-05 (PASS)

Tool chain (as its build reports it): JAX 0.12.1, jaxlib 0.12.1, XLA cpu backend, numpy 2.3.5
