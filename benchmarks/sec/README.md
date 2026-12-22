# Reproduce the SEC native-loop benchmark

The 19 modelx source trees and their CSV inputs live under `lifelib/libraries/uslib/products` and `lifelib/libraries/uklib/products`. `products.json` records each native planner configuration and the number of times to repeat the shipped portfolio. The build combines those settings with the product's `spec_sec.py` Cython cache sizes.

For CI, IUL, RILA, and US Term, the build replays the recorded schedules in `plans/` to preserve the phases and caching used for the published timings. It checks their source hashes and input layouts before emitting Cython with the pinned compiler.

Both modes use the same Data Cells and physical CSVs. The build reverses the eight Projection formula patches in `baseline/` in temporary model copies for the recursive comparison. It compares the two source models' shipped cash-flow rows before compilation. ULB and WP use the experimental native fund-date search in `fund_scan.py`. Verification checks each search date against the corresponding recursive policy Cell.

## Checkouts and dependencies

Use Linux, Python 3.12, GCC and G++, GNU `patch`, and `taskset`. The commands below assume the three repos are siblings and the current directory is this lifelib checkout on `sec-native-loop-lowering`.

```bash
git -C ../modelx-cython checkout --detach 4e18adeb0a3c9ec58f9567c3ee79e8a6ee4ec366
git -C ../modelx-benchmark-toolkit checkout --detach cac62ffaca21f09b3815764fb4bd4c7c3d3231f7
git worktree add --detach ../lifelib-planner 04ed423a047a0e8154727513223024a58da04fbe

python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install "modelx==0.33.0" "numpy==2.3.5" "pandas==2.2.3" \
  "Cython==3.3.2" "setuptools==84.2.1" "libcst==1.9.0" "MonkeyType==23.3.0"
python -m pip install --no-deps -e ../modelx-cython
export PYTHONPATH="$(cd ../modelx-benchmark-toolkit/pilot/incumbent/src && pwd)"
ulimit -s unlimited
```

The reference worktree supplies the pinned planner and arithmetic header used by modelx-cython. The benchmark toolkit supplies the existing SEC export and compiled gather helpers. Product formulas and data are read from this lifelib checkout.

## Build, verify, and time

```bash
python benchmarks/sec/build.py --output /tmp/sec-benchmark --reference ../lifelib-planner --jobs 4
python benchmarks/sec/benchmark.py --output /tmp/sec-benchmark --verify
taskset -c 0 python benchmarks/sec/benchmark.py --output /tmp/sec-benchmark
```

Choose a CPU from your allowed affinity list for the timed run. Wait for all builds to finish before timing. The scripts accept product names to run a subset. Use a fresh output directory when rebuilding a product. To repeat the larger VA or VUL measurements, pass `--copies 470 VA_US_SEC` or `--copies 744 VUL_US_SEC` to the benchmark script.

The timed runs start with compiled model import in a fresh Python process. They include CSV loading, input preparation, and projection through the first aggregate returned to Python. The script alternates the execution order across three paired runs and verifies the returned aggregate on each run. Verification receipts and timing samples are saved as `verification.json` and `timings.json` in the output directory. The default build uses `-O3 -march=native -ffp-contract=off`. Timing varies by host.
