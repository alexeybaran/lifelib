### Change A (MYGA)

Shared steps: converter 0.18 s; reference interpreter, shipped book 1.44 s (installing its output as the expected values 1 ms). The edit itself was scripted (a few ms).

| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |
|---|---|---|---|---|---|---|---|---|---|---|
| cpp | 4.65 | 0.02 | 5.15 | 1.12 | 1.20 | 1.11 | 1.16 | **6.3** | **16.0** | pass |
| rust | 7.28 | 0.03 |  | 9.05 | 9.20 | 2.32 | 1.27 | **8.9** | **23.5** | pass |
| codon | 8.46 | 0.05 |  | 13.82 | 14.02 | 1.20 | 1.28 | **10.1** | **31.9** | pass |
| julia | 11.91 | 8.02 |  | 17.19 | 11.02 | 16.04 | 15.86 | **21.5** | **61.7** | pass |
| dotnet | 3.35 | 0.18 |  | 3.48 | 3.46 | 5.00 | 4.03 | **5.1** | **17.6** | pass |

### Change B (VA)

Shared steps: converter 4.17 s; reference interpreter, shipped book 5.27 s (installing its output as the expected values 3 ms). The edit itself was scripted (a few ms).

| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |
|---|---|---|---|---|---|---|---|---|---|---|
| cpp | 17.67 | 0.05 | 30.55 | 6.97 | 5.35 | 5.02 | 4.09 | **27.2** | **79.1** | pass |
| rust | 23.17 | 0.06 |  | 25.54 | 25.31 | 4.73 | 3.69 | **32.7** | **68.7** | pass |
| codon | 12.49 | 0.09 |  | 21.32 | 21.36 | 3.57 | 3.66 | **22.0** | **59.3** | pass |
| julia | 38.57 | 34.89 |  | 22.11 | 16.63 | 22.92 | 22.58 | **82.9** | **93.7** | pass |
| dotnet | 3.74 | 0.37 |  | 3.95 | 3.93 | 18.12 | 16.15 | **13.6** | **51.6** | pass |

### Change C (MYGA)

Shared steps: converter 0.17 s; reference interpreter, shipped book 1.48 s (installing its output as the expected values 1 ms). The edit itself was scripted (a few ms).

| platform | loop-build f64 | loop-run shipped f64 + check | loop-build f32 (cpp only) | gpu-build f32 | gpu-build f64 | gpu-run shipped f64 + check | gpu-run shipped f32 + precision test | edit to verified CPU | edit to verified GPU | all checks |
|---|---|---|---|---|---|---|---|---|---|---|
| cpp | 4.67 | 0.02 | 5.09 | 2.04 | 1.22 | 1.08 | 1.12 | **6.3** | **16.9** | pass |
| rust | 7.30 | 0.03 |  | 9.31 | 9.19 | 1.11 | 1.27 | **9.0** | **22.5** | pass |
| codon | 8.40 | 0.05 |  | 13.77 | 13.74 | 1.21 | 1.28 | **10.1** | **31.7** | pass |
| julia | 11.99 | 8.20 |  | 16.80 | 11.11 | 16.05 | 16.00 | **21.8** | **61.6** | pass |
| dotnet | 3.31 | 0.18 |  | 3.44 | 3.56 | 4.90 | 3.96 | **5.1** | **17.5** | pass |

### Change C: what each platform reports

| platform | loop f64 (CPU) | GPU f64 | GPU f32 | process exit / ok |
|---|---|---|---|---|
| reference interpreter | `{"policies_with_errors": 2, "first_error": {"policy": 8, "flags": 2, "cell_id": 0}}` | | | exit 0 |
| cpp | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | exit 0, ok true |
| rust | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": null}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": null}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": null}` | exit 0, ok true |
| codon | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | exit 0, ok true |
| julia | `{"first_cell_id": null, "first_policy": 8, "flags": 2, "policies": 2}` | `{"first_cell_id": null, "first_policy": 8, "flags": 2, "policies": 2}` | `{"first_cell_id": null, "first_policy": 8, "flags": 2, "policies": 2}` | exit 0, ok true |
| dotnet | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | `{"policies": 2, "flags": 2, "first_policy": 8, "first_cell_id": 0}` | exit 0, ok true |
