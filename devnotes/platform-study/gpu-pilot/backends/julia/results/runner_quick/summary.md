# Back ends: summary

Stage `quick`. Machine: {"date_utc": "2026-12-10T05:23:03+00:00", "os": "Linux-6.18.44-fc-v1478-x86_64-with-glibc2.39", "python": "3.13.18", "logical_cpus": 4, "cpu_model": "Intel(R) Xeon(R) Processor @ 2.30GHz", "nvidia_smi": "not available (FileNotFoundError)", "nvidia_smi_cuda": null, "numpy": "2.5.3", "cupy": "not available (ModuleNotFoundError)", "cuda.bindings": "not available (ModuleNotFoundError)"}

## Pass / fail per platform

| platform | data-prep | loop f64 (timing books, twins1050) | gpu-check-cpu | precision mixed | precision f32 (information: all single) | minutes |
|---|---|---|---|---|---|---|
| julia | 4/4 ok | 4/4 pass | 8/8 ok | 4/4 pass | 6/6 pass | 10.9 |

## Headline: the main variant at the largest book

Main variant: mixed where the model's published double set is not empty (MYGA, ULSG), else f32 (VA, dv01_25bp). Cell: GPU kernel s (speed-up over the 8-worker loop in f64) / loop s in the main variant; precision test of the main variant against the platform's f64.

| model | book | variant | julia |
|---|---|---|---|
| myga | timing | mixed | GPU - / loop 0.175 / prec PASS |
| ulsg | timing | mixed | GPU - / loop 0.130 / prec PASS |
| va | timing | f32 | GPU - / loop 0.182 / prec PASS |
| dv01_25bp | twins1050 | f32 | GPU - / loop 0.772 / prec PASS |


## Times (seconds; loop on 8 workers; GPU kernel with its speed-up over the loop f64 / same precision)

| model | book | julia |
|---|---|---|
| myga | timing | loop f64 0.178; loop mixed 0.175 |
| ulsg | timing | loop f64 0.151; loop mixed 0.130 |
| va | timing | loop f64 0.185; loop f32 0.182 |
| dv01_25bp | twins1050 | loop f64 0.870; loop f32 0.772 |
