# jax

## Data preparation (`run.sh data-prep MODEL OUT`)

| model | result | prepare s | wall s |
|---|---|---|---|
| myga | ok | 0.959 | 1.12 |
| ulsg | ok | 0.181 | 0.30 |
| va | ok | 0.272 | 0.46 |
| dv01_25bp | ok | 0.237 | 0.39 |

## Runs

Times in seconds, best of the timed runs after a warm-up. Loop: the whole book on W workers. GPU: kernel time over every chunk, without transfers. Speed-up = loop on 4 workers (f64, and in the row's own precision) / GPU kernel. Correctness: the checker's tolerance for f64; for f32 and mixed the largest relative difference (the precision test is the next table).

| model | book | policies | precision | loop 1 worker | loop 4 workers | GPU kernel | GPU policies/s | speed-up over loop f64 / same precision | compile | host-to-device | device-to-host | peak device MB | correctness loop / GPU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| myga | shipped | 14 | f64 | 0.038 |  |  |  |  /  |  |  |  |  | pass / - |
| myga | shipped | 14 | f32 | 0.031 |  |  |  |  /  |  |  |  |  | rel 3.4e-05 / - |
| myga | shipped | 14 | mixed | 0.039 |  |  |  |  /  |  |  |  |  | rel 2.2e-05 / - |
| myga | timing | 11200 | f64 |  | 0.631 |  |  |  /  |  |  |  |  | pass / - |
| myga | timing | 11200 | f32 |  | 0.550 |  |  |  /  |  |  |  |  | rel 2.5e-05 / - |
| myga | timing | 11200 | mixed |  | 0.510 |  |  |  /  |  |  |  |  | rel 2.1e-05 / - |
| ulsg | shipped | 9 | f64 | 0.059 |  |  |  |  /  |  |  |  |  | pass / - |
| ulsg | shipped | 9 | f32 | 0.044 |  |  |  |  /  |  |  |  |  | rel 7.0e-03 / - |
| ulsg | shipped | 9 | mixed | 0.047 |  |  |  |  /  |  |  |  |  | rel 1.3e-04 / - |
| ulsg | timing | 9000 | f64 |  | 0.625 |  |  |  /  |  |  |  |  | pass / - |
| ulsg | timing | 9000 | f32 |  | 0.523 |  |  |  /  |  |  |  |  | rel 5.0e-04 / - |
| ulsg | timing | 9000 | mixed |  | 0.480 |  |  |  /  |  |  |  |  | rel 4.8e-05 / - |
| va | shipped | 23 | f64 | 0.173 |  |  |  |  /  |  |  |  |  | pass / - |
| va | shipped | 23 | f32 | 0.156 |  |  |  |  /  |  |  |  |  | rel 1.9e-03 / - |
| va | timing | 6647 | f64 |  | 1.680 |  |  |  /  |  |  |  |  | pass / - |
| va | timing | 6647 | f32 |  | 1.520 |  |  |  /  |  |  |  |  | rel 1.0e-04 / - |
| dv01_25bp | shipped | 14 | f64 | 1.737 |  |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | shipped | 14 | f32 | 1.566 |  |  |  |  /  |  |  |  |  | rel 1.3e-02 / - |
| dv01_25bp | twins1050 | 1050 | f64 |  | 4.591 |  |  |  /  |  |  |  |  | pass / - |
| dv01_25bp | twins1050 | 1050 | f32 |  | 3.436 |  |  |  /  |  |  |  |  | rel 3.5e-02 / - |

## Precision test (f32 and mixed; backends/precision/precision_check.py)

| model | form | book | variant | against | worst ratio to limit | result |
|---|---|---|---|---|---|---|
| myga | loop | shipped | f32 | own f64 | 0.943 | PASS |
| myga | loop | shipped | f32 | reference f64 | 0.943 | PASS |
| myga | loop | shipped | mixed | own f64 | 0.302 | PASS |
| myga | loop | shipped | mixed | reference f64 | 0.302 | PASS |
| ulsg | loop | shipped | f32 | own f64 | 4.820 | FAIL |
| ulsg | loop | shipped | f32 | reference f64 | 4.820 | FAIL |
| ulsg | loop | shipped | mixed | own f64 | 0.348 | PASS |
| ulsg | loop | shipped | mixed | reference f64 | 0.348 | PASS |
| va | loop | shipped | f32 | own f64 | 0.395 | PASS |
| va | loop | shipped | f32 | reference f64 | 0.395 | PASS |
| dv01_25bp | loop | shipped | f32 | own f64 | 0.136 | PASS |
| dv01_25bp | loop | shipped | f32 | reference f64 | 0.136 | PASS |
| dv01_25bp | loop | twins1050 | f32 | own f64 | 0.027 | PASS |
| dv01_25bp | loop | twins1050 | f32 | reference f64 | 0.027 | PASS |

## DV01 device-order totals from the checks without a GPU

| model | precision | book | total DV01 at time 0, relative to index order | limit | result |
|---|---|---|---|---|---|
| dv01_25bp | f64 | shipped | 2.9e-14 | 0.005 | PASS |
| dv01_25bp | f64 | twins1050 | 1.2e-12 | 0.005 | PASS |
| dv01_25bp | f32 | shipped | 0.0e+00 | 0.005 | PASS |
| dv01_25bp | f32 | twins1050 | 0.0e+00 | 0.005 | PASS |

## Checks without a GPU

- myga f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 110880/110880 within tolerance, 107236 bit-equal, max rel diff 1.29e-15"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 11 launches: 7920/7920 within tolerance, max rel diff 1.72e-13, kernel 2.314 s, compile 10.5 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": true, "detail": "1171 of 2734 vector operations of the month body are
- myga f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 81099/110880 within tolerance, 54971 bit-equal, max rel diff 1.40e-04"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 11 launches: 3354/7920 within tolerance, max rel diff 1.40e-04, kernel 1.810 s, compile 10.1 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": true, "detail": "18 of 2750 vector operations of the month body are flo
- myga mixed: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 81617/110880 within tolerance, 54971 bit-equal, max rel diff 1.27e-04"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 11 launches: 3359/7920 within tolerance, max rel diff 1.27e-04, kernel 1.984 s, compile 9.2 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": null, "detail": "70 of 2762 vector operations of the month body are floa
- ulsg f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 102195/102195 within tolerance, 96586 bit-equal, max rel diff 1.16e-12"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 9 launches: 11355/11355 within tolerance, max rel diff 2.17e-13, kernel 2.283 s, compile 7.5 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": true, "detail": "1091 of 2044 vector operations of the month body are 
- ulsg f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 85348/102195 within tolerance, 81834 bit-equal, max rel diff 4.12e-02"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 9 launches: 6448/11355 within tolerance, max rel diff 5.35e-03, kernel 1.597 s, compile 7.4 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": true, "detail": "33 of 2060 vector operations of the month body are floa
- ulsg mixed: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 85348/102195 within tolerance, 81834 bit-equal, max rel diff 1.24e-02"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 9 launches: 6448/11355 within tolerance, max rel diff 6.25e-04, kernel 1.941 s, compile 7.5 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": null, "detail": "39 of 2065 vector operations of the month body are floa
- va f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 338100/338100 within tolerance, 333622 bit-equal, max rel diff 2.24e-13"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 7 launches: 14700/14700 within tolerance, max rel diff 8.01e-14, kernel 8.696 s, compile 32.8 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": true, "detail": "3934 of 11696 vector operations of the month body a
- va f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, shipped book: 258238/338100 within tolerance, 225952 bit-equal, max rel diff 2.58e-02"}, {"what": "cpu-execution-timing", "ok": true, "detail": "timing book, chunk 1024 x 7 launches: 4612/14700 within tolerance, max rel diff 2.40e-02, kernel 7.119 s, compile 35.5 s"}, {"what": "flags", "ok": true, "detail": "{\"policies\": 0, \"flags\": 0, \"first_policy\": null, \"first_cell_id\": null}"}, {"what": "float64-ops-in-month-body", "ok": true, "detail": "22 of 11716 vector operations of the month body are 
- dv01_25bp f64: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, chunk 128 x 1 launches, 2.08 s, compile 14.3 s; checker: liability_pv.bin: 546 of 546 within tolerance (abs 0 + rel 1e-12); 216 bit-equal; max abs difference 2.910e-11, max relative 2.529e-15: PASS | dv01.bin: 36 of 36 within tolerance (abs 1e-06 + rel 1e-09); 23 bit-equal; max abs difference 2.328e-10, max relative 2.954e-12: PASS | cs01.bin: 36 of 36 within tolerance (abs 1e-06 + rel 1e-09); 35 bit-equal; max abs difference 1.164e-10, max relative 3.288e-14: PASS; device-order dv01 vs index order: 7.
- dv01_25bp f32: ok [{"what": "cpu-execution-shipped", "ok": true, "detail": "the GPU program on the CPU device, chunk 128 x 1 launches, 1.62 s, compile 13.6 s; checker: liability_pv.bin: 26 of 546 within tolerance (abs 0 + rel 1e-12); 26 bit-equal; max abs difference 2.915e-01, max relative 3.134e-05: FAIL | dv01.bin: 0 of 36 within tolerance (abs 1e-06 + rel 1e-09); 0 bit-equal; max abs difference 7.371e-01, max relative 7.349e-03: FAIL | cs01.bin: 0 of 36 within tolerance (abs 1e-06 + rel 1e-09); 0 bit-equal; max abs difference 1.754e+00, max relative 1.264e-02: FAIL; device-order dv01 vs index order: 0.0e+00"
