Estimated laptop durations, from the journals in dry-quick2 (this machine). Measured here: data-prep, loop-build, and the per-core loop rate on the timing book and twins1050 (1 worker), with each command's start-up. Scaled: by policies to each book, 8 workers at a speed-up of 6.5 over 1, laptop core speed 1.00 x this machine's, one warm-up plus 1 (quick) or 3 (full) timed runs, JAX capped at 900 s per command. Assumed (no GPU here): gpu-build as long as loop-build, gpu-run as long as the 8-worker loop run of the same case.

| platform | quick (min) | full (min) |
|---|---|---|
| codon | 3.2 | 17.6 |
| cpp | 1.4 | 18.3 |
| dotnet | 1.1 | 24.0 |
| jax | 8.4 | 122.4 |
| julia | 8.4 | 38.2 |
| mojo | 3.3 | 19.3 |
| rust | 1.1 | 16.8 |
| **all, one after another** | **27** | **257** |
