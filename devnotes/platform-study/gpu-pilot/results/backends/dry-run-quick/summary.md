# Back ends: summary

Stage `quick`. Machine: {"date_utc": "2026-12-10T05:43:22+00:00", "os": "Linux-6.18.44-fc-v1478-x86_64-with-glibc2.39", "python": "3.13.18", "logical_cpus": 4, "cpu_model": "Intel(R) Xeon(R) Processor @ 2.30GHz", "nvidia_smi": "not available (FileNotFoundError)", "nvidia_smi_cuda": null, "numpy": "2.5.3", "cupy": "not available (ModuleNotFoundError)", "cuda.bindings": "not available (ModuleNotFoundError)"}

## Pass / fail per platform

| platform | data-prep | loop f64 (timing books, twins1050) | gpu-check-cpu | precision mixed | precision f32 (information: all single) | minutes |
|---|---|---|---|---|---|---|
| rust | 4/4 ok | 4/4 pass | 9/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.1 |
| cpp | 4/4 ok | 4/4 pass | 9/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.0 |
| codon | 4/4 ok | 4/4 pass | 9/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.0 |
| mojo | 4/4 ok | 4/4 pass | 10/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.0 |
| julia | 4/4 ok | 4/4 pass | 10/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.0 |
| dotnet | 4/4 ok | 4/4 pass | 9/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.0 |
| jax | 4/4 ok | 4/4 pass | 10/10 ok | 4/4 pass | 8/10 pass (fails: ulsg) | 0.0 |

## Headline: the main variant at the largest book

Main variant: mixed where the model's published double set is not empty (MYGA, ULSG), else f32 (VA, dv01_25bp). Cell: GPU kernel s (speed-up over the 4-worker loop in f64) / loop s in the main variant; precision test of the main variant against the platform's f64.

| model | book | variant | rust | cpp | codon | mojo | julia | dotnet | jax |
|---|---|---|---|---|---|---|---|---|---|
| myga | timing | mixed | GPU - / loop 0.125 / prec PASS | GPU - / loop 0.146 / prec PASS | GPU - / loop 0.132 / prec PASS | GPU - / loop 0.140 / prec PASS | GPU - / loop 0.214 / prec PASS | GPU - / loop 0.143 / prec PASS | GPU - / loop 0.510 / prec PASS |
| ulsg | timing | mixed | GPU - / loop 0.110 / prec PASS | GPU - / loop 0.091 / prec PASS | GPU - / loop 0.087 / prec PASS | GPU - / loop 0.089 / prec PASS | GPU - / loop 0.153 / prec PASS | GPU - / loop 0.165 / prec PASS | GPU - / loop 0.480 / prec PASS |
| va | timing | f32 | GPU - / loop 0.211 / prec PASS | GPU - / loop 0.250 / prec PASS | GPU - / loop 0.149 / prec PASS | GPU - / loop 0.164 / prec PASS | GPU - / loop 0.266 / prec PASS | GPU - / loop 0.662 / prec PASS | GPU - / loop 1.520 / prec PASS |
| dv01_25bp | twins1050 | f32 | GPU - / loop 0.594 / prec PASS | GPU - / loop 0.519 / prec PASS | GPU - / loop 0.665 / prec PASS | GPU - / loop 0.625 / prec PASS | GPU - / loop 0.987 / prec PASS | GPU - / loop 0.583 / prec PASS | GPU - / loop 3.436 / prec PASS |


## Times (seconds; loop on 4 workers; GPU kernel with its speed-up over the loop f64 / same precision)

| model | book | rust | cpp | codon | mojo | julia | dotnet | jax |
|---|---|---|---|---|---|---|---|---|
| myga | timing | loop f64 0.153; loop f32 0.119; loop mixed 0.125 | loop f64 0.141; loop f32 0.116; loop mixed 0.146 | loop f64 0.152; loop f32 0.115; loop mixed 0.132 | loop f64 0.169; loop f32 0.133; loop mixed 0.140 | loop f64 0.200; loop f32 0.192; loop mixed 0.214 | loop f64 0.159; loop f32 0.143; loop mixed 0.143 | loop f64 0.631; loop f32 0.550; loop mixed 0.510 |
| ulsg | timing | loop f64 0.118; loop f32 0.112; loop mixed 0.110 | loop f64 0.127; loop f32 0.093; loop mixed 0.091 | loop f64 0.128; loop f32 0.081; loop mixed 0.087 | loop f64 0.138; loop f32 0.088; loop mixed 0.089 | loop f64 0.164; loop f32 0.140; loop mixed 0.153 | loop f64 0.159; loop f32 0.172; loop mixed 0.165 | loop f64 0.625; loop f32 0.523; loop mixed 0.480 |
| va | timing | loop f64 0.272; loop f32 0.211 | loop f64 0.235; loop f32 0.250 | loop f64 0.164; loop f32 0.149 | loop f64 0.191; loop f32 0.164 | loop f64 0.234; loop f32 0.266 | loop f64 0.472; loop f32 0.662 | loop f64 1.680; loop f32 1.520 |
| dv01_25bp | twins1050 | loop f64 0.816; loop f32 0.594 | loop f64 0.906; loop f32 0.519 | loop f64 0.880; loop f32 0.665 | loop f64 0.954; loop f32 0.625 | loop f64 0.958; loop f32 0.987 | loop f64 0.712; loop f32 0.583 | loop f64 4.591; loop f32 3.436 |
