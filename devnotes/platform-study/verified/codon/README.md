# C · Codon CPU cross-check

Run the VA experiment first. From verified, point PLAN to that run's absolute va/lag2 directory and TOOLKIT to the pinned modelx-benchmark-toolkit checkout, then run

```sh
PLAN=/absolute/path/to/va/lag2 TOOLKIT=/absolute/path/to/toolkit bash codon/replay.sh
```

The measured source plan was build/fast/lag2. Replay now checks the one-worker reference against the journal. The script reassembles and checks the toolkit's Codon 0.20.8 archive on first use, then stages the pinned Codon generator, loop, runtime and the single new VA schedule in a clean directory. It sets --fp-contract=off in the copied runner to match the study contract. The original source stays unchanged. The input directory is empty until compilation finishes.

Acceptance requires every projected and padded value in the 23 × 20 × 735 FP64 book to agree with the C++ worker and with the shipped book plus the independently computed lag-2 change to expenses and net cash flow. The fee uses 1% of the premium two months earlier. The delayed-issue policy has zero premium before issue. Zeros must remain exact. The 22 × 735 discrete entries per policy must match C++ exactly. The C++ reference is selected by its one-worker receipt.

The pinned runner saves the warm-up result. Its seven subsequent observations per worker count are exploratory timings, with concurrent workloads on the same host. The saved results verify the warm-up. No per-repeat checks, throughput ranking, device execution, NVRTC installation or standalone deployment are inferred from the runner's default toolchain metadata.

Both worker counts passed. All 338,100 FP64 values matched C++ byte for byte and 371,910 discrete values matched exactly. The largest absolute deviation from the independent reconstruction was 2.85e-14 or less. Generator compilation took 90.39 seconds and worker compilation 34.62 seconds with other trials active. Worker compilation exceeded the provisional 15-second target in this run.
