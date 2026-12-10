# GPU pilot on the laptop: report

Filled from `gpu/results-windows/results.md` and `results.json` (main run), plus two smaller runs at 1,000,000
policies whose output is in `gpu/results-windows/float32-1m/` and `gpu/results-windows/cpu8-1m/`. Only numbers
the runs produced are given. Speed-ups for the 1,000,000-policy rows are computed here from those runs' times, with
the same formula as results.md.

**Scope changed from the prepared full run, at the person's request:**
- The CPU baselines ran on **1, 4 and 8 threads**, not 1 thread and all 16 logical CPUs. "All cores" below therefore
  means **8 threads** (the CPU has 8 physical cores), and every speed-up is against the **8-thread** CPU loop.
- **1,000,000 policies were run only for float32 on the GPU routes, and for the CPU loop on 8 threads.** There is no
  1-thread or 4-thread CPU run, no recursive form, and no float64 GPU run at that size.
- To time 4 and 8 threads, an optional `--cpu-threads` argument (for example `1,4,8`; default unchanged: 1 and all
  cores) was added to `gpu/run_gpu_pilot.py` on the laptop. It is not committed. Nothing in the generated model code
  or the checks was changed.

## Machine and run

| item | value |
|---|---|
| CPU model, logical CPUs | AMD Ryzen 7 5800H with Radeon Graphics, 16 logical CPUs (8 physical cores), 32 GB RAM |
| GPU, VRAM, driver, CUDA version reported by nvidia-smi | NVIDIA GeForce RTX 3070 Laptop GPU (compute capability 8.6, 40 SMs), 8192 MiB, driver 621.47, CUDA 13.5 |
| Windows version | Windows 11 Pro, 10.0.26300 |
| on mains / power plan or power mode | on mains: True. Power plan recorded by the runner: Balanced (381b4222-…). Windows power mode on mains: Best performance (overlay ded574b5-45a0-4f42-8737-46345c09c238), checked before the run |
| Python, CuPy, NVRTC wheel, cuda-bindings versions | Python 3.12.2, numpy 2.5.3, CuPy 14.2.0 (cupy-cuda13x), nvidia-cuda-nvrtc 13.5.79 (NVRTC 13.5), nvidia-cuda-runtime 13.5.76, nvidia-cuda-crt 13.5.79, cuda-bindings 13.5.1 (installed; not used, route a ran through CuPy) |
| .NET SDK version, ILGPU and ILGPU.Algorithms versions | 10.0.405, 1.5.3, 1.5.3 |
| run command(s) | `$env:PILOT_DOTNET = 'C:\claude\dotnet\dotnet.exe'`, then:<br>1. `gpu\.venv\Scripts\python.exe gpu\run_gpu_pilot.py --quick` (quick check; all cases passed)<br>2. `... run_gpu_pilot.py --sizes timing,100000 --cpu-threads 1,4,8` (main run)<br>3. `... run_gpu_pilot.py --sizes 1000000 --precs float --routes cupy,ilgpu --out gpu\results-windows\float32-1m`<br>4. `... run_gpu_pilot.py --sizes 1000000 --precs double --routes cpu --cpu-threads 8 --out gpu\results-windows\cpu8-1m` |
| total run time | main run 1,302 s (21.7 min); float32 at 1,000,000 policies 108 s; CPU 8 threads at 1,000,000 policies 345 s |
| anything else running, thermal throttling noticed | No other work was done on the laptop during the runs, but ordinary desktop apps were left open (20 desktop processes appeared in nvidia-smi at set-up, 1,459 MiB of GPU memory in use, GPU idle at P8). Clocks and temperatures were not monitored during the runs. |

Set-up (`gpu\setup_windows.ps1`) ran without errors and needed no fixes. Its check printed `double-precision kernel ran:
1.1610366723739942`, followed by nvidia-smi. In `setup.txt` the user folder in two Python paths is replaced by
`<user>`, and the names of the desktop processes nvidia-smi listed are removed.

## Results

One table per model. The times cover the calculation of the whole book, in seconds: best of 3 timed runs after a
warm-up.
- **Policies/s:** policies divided by that time.
- **GPU columns:** kernel time only. Transfers and compile are in the next section.
- **Speed-up:** CPU loop time on 8 threads divided by GPU time, for the same model and book size. For float32 it is
  still against the CPU float64 loop; the CPU forms are float64 only.
- **Correctness:** `pass` (within the model's tolerance of the expected totals) or, for float32, the largest
  relative difference. The float32 cases are reported by the runner as "not within tolerance" of the float64
  tolerance; that is expected and is not a failure.

### MYGA (timing book: 11,200 policies)

| policies | precision | CPU loop 1 thread s | CPU loop 8 threads s | CPU recursive 8 threads s | GPU a (CuPy) s | GPU b (ILGPU) s | CPU 8 threads pol/s | GPU a pol/s | GPU b pol/s | speed-up a | speed-up b | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11,200 | float64 | 0.991 | 0.171 | 0.547 | 0.070 | 0.976 | 65,583 | 159,527 | 11,471 | 2.4 | 0.18 | pass / pass / pass |
| 11,200 | float32 | – | – | – | 0.011 | 0.036 | – | 1,045,078 | 313,280 | 15.9 | 4.8 | – / max rel 2.5e-05 / max rel 2.1e-05 |
| 100,000 | float64 | 8.891 | 1.568 | 4.997 | 0.631 | 4.325 | 63,779 | 158,548 | 23,121 | 2.5 | 0.36 | pass / pass / pass |
| 100,000 | float32 | – | – | – | 0.068 | 0.125 | – | 1,479,542 | 801,135 | 23.2 | 12.6 | – / max rel 2.5e-05 / max rel 2.1e-05 |
| 1,000,000 | float64 | not run | 16.003 | – | not run | not run | 62,490 | – | – | – | – | pass / – / – |
| 1,000,000 | float32 | – | – | – | 0.683 | 1.225 | – | 1,464,193 | 816,439 | 23.4 | 13.1 | – / max rel 2.5e-05 / max rel 2.1e-05 |

### ULSG (timing book: 9,000 policies)

| policies | precision | CPU loop 1 thread s | CPU loop 8 threads s | CPU recursive 8 threads s | GPU a (CuPy) s | GPU b (ILGPU) s | CPU 8 threads pol/s | GPU a pol/s | GPU b pol/s | speed-up a | speed-up b | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9,000 | float64 | 0.831 | 0.134 | 0.588 | 0.040 | 0.455 | 67,005 | 223,136 | 19,791 | 3.3 | 0.29 | pass / pass / pass |
| 9,000 | float32 | – | – | – | 0.010 | 0.025 | – | 924,243 | 365,057 | 13.8 | 5.4 | – / max rel 4.9e-04 / max rel 4.9e-04 |
| 100,000 | float64 | 9.211 | 1.693 | 7.368 | 0.574 | 3.363 | 59,050 | 174,319 | 29,737 | 3.0 | 0.50 | pass / pass / pass |
| 100,000 | float32 | – | – | – | 0.081 | 0.123 | – | 1,239,578 | 814,928 | 21.0 | 13.8 | – / max rel 4.9e-04 / max rel 4.9e-04 |
| 1,000,000 | float64 | not run | 17.003 | – | not run | not run | 58,812 | – | – | – | – | pass / – / – |
| 1,000,000 | float32 | – | – | – | 0.804 | 1.209 | – | 1,243,506 | 826,827 | 21.1 | 14.1 | – / max rel 4.9e-04 / max rel 4.9e-04 |

### VA (timing book: 6,647 policies)

| policies | precision | CPU loop 1 thread s | CPU loop 8 threads s | CPU recursive 8 threads s | GPU a (CuPy) s | GPU b (ILGPU) s | CPU 8 threads pol/s | GPU a pol/s | GPU b pol/s | speed-up a | speed-up b | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6,647 | float64 | 1.777 | 0.305 | 0.626 | 0.075 | 0.549 | 21,827 | 88,248 | 12,099 | 4.0 | 0.56 | pass / pass / pass |
| 6,647 | float32 | – | – | – | 0.056 | 0.085 | – | 117,788 | 78,591 | 5.4 | 3.6 | – / max rel 1.0e-04 / max rel 1.0e-04 |
| 100,000 | float64 | 26.274 | 4.575 | 9.030 | 0.914 | 3.959 | 21,859 | 109,387 | 25,262 | 5.0 | 1.2 | pass / pass / pass |
| 100,000 | float32 | – | – | – | 0.660 | 0.669 | – | 151,518 | 149,533 | 6.9 | 6.8 | – / max rel 1.0e-04 / max rel 1.0e-04 |
| 1,000,000 | float64 | not run | 47.558 | – | not run | not run | 21,027 | – | – | – | – | pass / – / – |
| 1,000,000 | float32 | – | – | – | 3.715 | 6.640 | – | 269,198 | 150,602 | 12.8 | 7.2 | – / max rel 1.0e-04 / max rel 1.0e-04 |

The recursive form is not run at 1,000,000 policies (the runner leaves it out above 100,000).

Largest relative differences of the float64 GPU results against the expected totals, from the log (all within
tolerance): route a 8.0e-14 to 1.6e-13 on the timing books and 1.9e-15 to 4.1e-15 at 100,000 policies; route b
8.0e-14 to 2.4e-13 on the timing books and 4.8e-14 to 1.7e-13 at 100,000 policies.

### CPU thread scaling (C# forms, float64, best of 3, seconds)

| model | policies | loop 1 thread | loop 4 threads | loop 8 threads | recursive 1 thread | recursive 4 threads | recursive 8 threads |
|---|---|---|---|---|---|---|---|
| MYGA | 11,200 | 0.991 | 0.290 | 0.171 | 3.129 | 0.847 | 0.547 |
| MYGA | 100,000 | 8.891 | 2.441 | 1.568 | 27.541 | 7.705 | 4.997 |
| MYGA | 1,000,000 | – | – | 16.003 | – | – | – |
| ULSG | 9,000 | 0.831 | 0.248 | 0.134 | 3.594 | 0.974 | 0.588 |
| ULSG | 100,000 | 9.211 | 2.695 | 1.693 | 40.248 | 11.195 | 7.368 |
| ULSG | 1,000,000 | – | – | 17.003 | – | – | – |
| VA | 6,647 | 1.777 | 0.469 | 0.305 | 3.374 | 0.974 | 0.626 |
| VA | 100,000 | 26.274 | 7.528 | 4.575 | 50.331 | 14.285 | 9.030 |
| VA | 1,000,000 | – | – | 47.558 | – | – | – |

Every CPU case passed its check.

## Compile, transfers and device memory

- **Route a:** compile is NVRTC, and host-to-device is the book upload.
- **Route b:** compile is ILGPU's kernel load (IL to PTX plus module load), and host-to-device is the Book's
  allocation and copy.
- **Both routes:** device-to-host is the copy of the monthly totals only.
- A route a compile of 0.00 s (ULSG float32) is CuPy reusing the kernel it compiled and cached during the quick
  check.

| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | device data MB | peak device allocation MB |
|---|---|---|---|---|---|---|---|---|---|---|
| MYGA | 11,200 | float64 | a | 2.20 | 0.002 | 0.070 | 0.0001 | 44672 | 3.4 | 9 |
| MYGA | 11,200 | float64 | b | 3.04 | 0.036 | 0.976 | 0.0017 | 11136 | 3.4 | 9 |
| MYGA | 11,200 | float32 | a | 1.43 | 0.002 | 0.011 | 0.0001 | 237952 | 2.7 | 8 |
| MYGA | 11,200 | float32 | b | 2.78 | 0.040 | 0.036 | 0.0022 | 11136 | 2.7 | 8 |
| MYGA | 100,000 | float64 | a | 2.20 | 0.031 | 0.631 | 0.0005 | 11136 | 30.5 | 36 |
| MYGA | 100,000 | float64 | b | 1.78 | 0.056 | 4.325 | 0.0019 | 65536 | 30.5 | 62 |
| MYGA | 100,000 | float32 | a | 1.43 | 0.009 | 0.068 | 0.0002 | 234496 | 23.7 | 71 |
| MYGA | 100,000 | float32 | b | 1.78 | 0.054 | 0.125 | 0.0020 | 65536 | 23.7 | 55 |
| MYGA | 1,000,000 | float32 | a | 2.62 | 0.054 | 0.683 | 0.0003 | 188544 | 236.5 | 326 |
| MYGA | 1,000,000 | float32 | b | 2.51 | 0.201 | 1.225 | 0.0024 | 65536 | 236.5 | 268 |
| ULSG | 9,000 | float64 | a | 1.10 | 0.002 | 0.040 | 0.0001 | 29952 | 1.9 | 8 |
| ULSG | 9,000 | float64 | b | 0.94 | 0.030 | 0.455 | 0.0032 | 8960 | 1.9 | 8 |
| ULSG | 9,000 | float32 | a | 0.00 | 0.001 | 0.010 | 0.0001 | 210176 | 1.5 | 8 |
| ULSG | 9,000 | float32 | b | 0.91 | 0.030 | 0.025 | 0.0036 | 8960 | 1.5 | 8 |
| ULSG | 100,000 | float64 | a | 1.10 | 0.018 | 0.574 | 0.0002 | 10368 | 21.4 | 28 |
| ULSG | 100,000 | float64 | b | 1.01 | 0.049 | 3.363 | 0.0019 | 65536 | 21.4 | 66 |
| ULSG | 100,000 | float32 | a | 0.00 | 0.005 | 0.081 | 0.0003 | 208640 | 16.4 | 84 |
| ULSG | 100,000 | float32 | b | 0.93 | 0.042 | 0.123 | 0.0024 | 65536 | 16.4 | 61 |
| ULSG | 1,000,000 | float32 | a | 0.00 | 0.033 | 0.804 | 0.0003 | 208000 | 164.0 | 305 |
| ULSG | 1,000,000 | float32 | b | 0.92 | 0.139 | 1.209 | 0.0022 | 65536 | 164.0 | 208 |
| VA | 6,647 | float64 | a | 10.70 | 0.003 | 0.075 | 0.0002 | 16640 | 4.7 | 11 |
| VA | 6,647 | float64 | b | 15.71 | 0.044 | 0.549 | 0.0032 | 6528 | 4.7 | 11 |
| VA | 6,647 | float32 | a | 10.07 | 0.002 | 0.056 | 0.0006 | 25984 | 3.0 | 9 |
| VA | 6,647 | float32 | b | 12.93 | 0.043 | 0.085 | 0.0032 | 6528 | 3.0 | 9 |
| VA | 100,000 | float64 | a | 10.70 | 0.032 | 0.914 | 0.0002 | 8704 | 43.1 | 51 |
| VA | 100,000 | float64 | b | 7.17 | 0.075 | 3.959 | 0.0022 | 65536 | 43.1 | 101 |
| VA | 100,000 | float32 | a | 10.07 | 0.029 | 0.660 | 0.0002 | 10240 | 31.1 | 40 |
| VA | 100,000 | float32 | b | 6.89 | 0.072 | 0.669 | 0.0023 | 65536 | 31.1 | 89 |
| VA | 1,000,000 | float32 | a | 11.00 | 0.201 | 3.715 | 0.0008 | 28416 | 302.3 | 327 |
| VA | 1,000,000 | float32 | b | 13.82 | 0.262 | 6.640 | 0.0023 | 65536 | 302.3 | 360 |

Build cost per form, from `builds` in results.json (main run). The C# forms share one schedule generation per model
(MYGA 0.10 s, ULSG 0.78 s, VA 3.07 s), not included in the build times.

| model | C# loop build s | C# recursive build s | route a generate s (float64 / float32) | route b generate + dotnet build s (float64 / float32) |
|---|---|---|---|---|
| MYGA | 3.06 | 3.15 | 0.13 / 0.13 | 3.08 / 3.24 |
| ULSG | 3.07 | 3.18 | 0.82 / 0.81 | 2.09 / 2.10 |
| VA | 3.25 | 3.50 | 3.31 / 3.23 | 6.27 / 6.62 |

## How the GPU routes work (unchanged from the preparation; correct it if the run shows otherwise)

- **Source:** both routes are generated from the schedule that produces the C# loop form. Route a is CUDA C++,
  compiled at run time by NVRTC through CuPy. Route b is C# compiled to PTX by ILGPU.
- **Threads:** one GPU thread per policy, with the month loop inside the kernel. The history rings are per-thread
  local memory.
- **Totals, reduced on the device:** each month, a block of 128 threads adds its policies' values by a warp shuffle
  tree, then the four warps in order. The result goes to one partial per block, quantity and month. A second kernel
  adds the partials over the blocks of a chunk into the totals, in block order. Only the totals (quantities ×
  months doubles) are copied back. Per-policy results are copied back only for the timing-book check of route a.
- **Precision:**
  - float64 is the CPU code's arithmetic. Route a is compiled with FMA contraction off (`--fmad=false`). Route b
    leaves that to ILGPU and the PTX assembler, so a few values may differ in the last bits. Its `Pow` is ILGPU.Algorithms'
    software exp/log (measured relative error up to 8.3e-13 against `Math.Pow`), and the exact `round(x, n)` uses
    inline PTX `fma.rn`. Both routes are checked to the model's tolerance.
  - float32 runs every floating value and constant in float, with integer month and index arithmetic unchanged.
  - The partials and the totals are accumulated in float64 in both cases.
- **Book:** the per-policy data of the whole book is materialised on the device (row n = shipped policy n mod P),
  and the kernels run in chunks.

The run did not contradict any of this: both routes compiled and ran every model in both precisions on the GPU, and
every float64 case matched the expected totals within tolerance.

## Findings

- **GPU against the 8-thread CPU loop.** At 100,000 policies, float64:
  - Route a: 2.5× (MYGA), 3.0× (ULSG), 5.0× (VA).
  - Route b: 0.36× (MYGA), 0.50× (ULSG), 1.2× (VA); slower than the CPU except on VA.

  At 1,000,000 policies (float32 GPU against the float64 CPU loop): route a 23.4× (MYGA), 21.1× (ULSG), 12.8× (VA);
  route b 13.1×, 14.1×, 7.2×.
- **float32 against float64:**
  - Speed: at 100,000 policies route a's kernel is 9.3× faster in float32 for MYGA (0.631 → 0.068 s), 7.1× for ULSG
    (0.574 → 0.081 s) and 1.4× for VA (0.914 → 0.660 s). Route b's is 35× (MYGA), 27× (ULSG) and 5.9× (VA) faster.
  - Largest relative differences (same at every book size): MYGA 2.5e-05 (a) / 2.1e-05 (b); ULSG 4.9e-04 / 4.9e-04;
    VA 1.0e-04 / 1.0e-04.
- **Route a against route b:**
  - float64: route a is 4.3–14× faster than route b (timing books and 100,000 policies).
  - float32: route a is 1.5–3.3× faster on MYGA and ULSG, and about equal on VA at 100,000 policies (0.660 against
    0.669 s).
  - Route a's float64 throughput did not grow with the book (MYGA about 159,000 policies/s at both 11,200 and
    100,000 policies).
  - Whether these differences are material: see the next section.
- **Compile and transfer costs against kernel time:**
  - Host-to-device is at most 0.26 s, and device-to-host at most 0.004 s, in every case.
  - Compile is the largest fixed cost: NVRTC 1.1–2.6 s for MYGA and ULSG and 10–11 s for VA. The ILGPU kernel load
    is 0.9–3.0 s for MYGA and ULSG and 6.9–15.7 s for VA.
  - For VA at 100,000 policies, the compile (10.7 s route a, 7.2 s route b) is longer than the float64 kernel
    (0.914 s, 3.959 s).
- **Anything that failed, and its error text:** no case failed, in any run. The runner itself has one problem
  unrelated to the results: `run_gpu_pilot.py --help` fails with `ValueError: unsupported format character 'P'
  (0x50) at index 14`, because the `--modular` help text contains a bare `%`. Normal runs are unaffected.
- **Observations: clocks, throttling, the watchdog, battery:**
  - No watchdog (TDR) errors or display freezes were recorded. Launch times per chunk were not recorded.
  - On mains throughout. Clocks and temperatures were not monitored.
  - Two earlier attempts at the full run were stopped by request before they finished: one with the 1,000,000
    size, one with 16 CPU threads. Their partial output was discarded; only the runs listed above are reported.

## Are the float32 differences material?

The run's check gives one number per case: the largest relative difference over the totals, counting only values
at least 1e-3 of the largest total in the book. To see where the differences come from, route a was rerun on the
laptop GPU in both precisions:
- per policy on each model's shipped book (14, 9 and 23 policies);
- as totals of the timing book.

The results were compared with the shipped float64 references, quantity by quantity and month by month. The
scripts and their full output are in `gpu/results-windows/float32-analysis/`. They use the runner's own
generation, compile and run code, and nothing was changed.

**Totals (what a projection of the book reports).** These are small for every quantity:
- Monthly cash-flow totals (premiums, claims, expenses, withdrawals, net cash flow): largest relative difference
  on any month where the quantity is at least 1e-3 of its own peak:
  - MYGA 2.1e-05 (claims_death);
  - ULSG 1.0e-04 (claims_lapse);
  - VA 1.3e-04 (withdrawals).
- Net cash flow summed over the whole projection: 3.5e-06 (MYGA), 3.0e-07 (ULSG), 3.9e-06 (VA).
- The largest per-quantity difference in the totals is ULSG's shadow account, `sg_pp`: 4.9e-04 in one month, and
  1.4e-04 summed over the projection.

**Per policy.** The large relative differences behind the 4.0e-2 (ULSG) and 2.6e-2 (VA) per-policy figures are
small numbers near the end of a run-off, not large errors:
- VA: every account value is within 1.4 currency units of float64, at most 1.4e-05 of the policy's largest
  account value. The largest relative difference, 1.2e-02, is in the last month before an account is exhausted:
  112.74 against 111.37. In every policy the account is exhausted in the same month in both precisions.
- ULSG: the 1.2e-02 on `mth_deduction_forgone_pp` is the first month the account runs out: 71.44 against 70.60,
  the same 0.8 difference in the remaining account value.
- MYGA: every quantity is within 1.4e-04 of float64 per policy. The largest is the market value adjustment in
  the months before maturity, where it runs down to zero.

**Discrete outcomes did not change.**
- ULSG's `status`, `grace_mth` and `is_guar_active` are identical to float64 for every policy and month.
- In VA, the month each account is exhausted is identical in every policy.

**The one place float32 comes close to mattering: the ULSG shadow account.**
- `sg_pp` is the notional balance behind the no-lapse guarantee test (`is_guar_active`: shadow account less loan
  greater than zero). It is never paid. Its float32 error compounds with the projection:
  - In policy 2 it grows from 1 at month 120 to 114 at month 480 and 4,547 at month 731, against a balance of
    943,259. That is 4.8e-03 of the balance, the largest scaled per-policy error in any model.
  - 5.2% of ULSG's significant per-policy shadow-account values differ by more than 1e-3.
- In this book the test never flips, and the shadow balance never changes sign under float32. The closest approach
  is policies 1 and 8: a balance of −2,017.88 against a float32 error of 80.17, a margin of 25 times the error.
- A flip would change whether a policy lapses, which moves its later cash flows completely. A real portfolio has
  many more distinct policies than the 9 shipped points. Some of them will sit closer to zero, so flips cannot be
  ruled out from this book.
- The books at 100,000 and 1,000,000 policies repeat the same shipped policies, so they add no new cases to this
  test.

**Conclusion:**
- For aggregate cash flows, float32's differences (at most about 1e-4 in a month, 4e-6 over the projection) are
  well below what would normally be material.
- For ULSG they are not safe to ignore. The shadow account's error grows to 0.5% over 60 years, and it decides a
  discrete lapse outcome.
- A float32 run of ULSG would need either the shadow account (and the account value it is tested beside) kept in
  float64, or a check of how close each policy's test comes to zero.
- This was not tried here. The generated code was not changed.

## Why the GPU speed-ups differ between models at 1,000,000 policies

Route a's float32 speed-ups at 1,000,000 policies are 23.4× (MYGA), 21.1× (ULSG) and 12.8× (VA). Three checks
were run on the laptop after the benchmark, with the runner's own code and nothing changed:
- the kernels' register and local-memory use, from CuPy;
- throughput against chunk size (policies per launch);
- a rerun of route a for MYGA and VA at 100,000 policies, with `nvidia-smi` logging clocks every 0.5 s.

The scripts and output are in `gpu/results-windows/float32-analysis/`: `chunk_sweep.*`, and `recheck-100k/`.

**Cost per policy-month (float32, 1,000,000 policies, route a)**

| | MYGA | ULSG | VA |
|---|---|---|---|
| projection months | 495 | 757 | 735 |
| CPU loop 8 threads, million policy-months/s | 30.9 | 44.5 | 15.5 |
| GPU route a, million policy-months/s | 725 | 941 | 198 |
| registers per thread | 128 | 128 | 64 |
| local memory per thread | 528 B | 616 B | 2,192 B |
| blocks of 128 per SM; policies in one full wave (40 SMs) | 4; 20,480 | 4; 20,480 | 8; 40,960 |

- **VA is relatively heavier on the GPU.** Per policy-month, VA costs 2.9 times ULSG on the CPU but 4.8 times on
  the GPU, which accounts for most of its lower speed-up.
  - Its per-thread state in local memory is 3.5–4 times that of the other models: about 90 MB at full occupancy,
    far beyond the 4 MB L2 cache.
  - It also reads 2 MB of tables, against 5 kB for MYGA and ULSG.
  - Its kernel code is 3–7 times larger (route b cubin: 446 kB, against 61 kB for ULSG and 163 kB for MYGA).

  These are likely causes; they were not profiled.

**Throughput against chunk size (float32, 1,000,000 policies, route a, policies/s)**

| chunk (blocks of 128) | MYGA | ULSG | VA |
|---|---|---|---|
| 2,560 (20) | 389,973 | 408,643 | 77,934 |
| 5,120 (40) | 778,893 | 813,771 | 104,410 |
| 10,240 (80) | 1,192,372 | 1,047,571 | 152,484 |
| 20,480 (160) | 1,440,959 | 1,223,716 | 217,920 |
| 40,960 (320) | 1,438,189 | 1,229,911 | 292,376 |
| 81,920 (640) | 1,444,652 | 1,241,523 | 286,496 |
| 131,072 (1,024) | – | – | 262,393 |
| 163,840 (1,280) | 1,495,491 | 1,255,105 | – |
| 262,144 (2,048) | 1,516,048 | 1,266,968 | – |

- **MYGA and ULSG** reach full speed from 20,480 policies per launch, one full wave at 4 blocks per SM. The
  benchmark's chunks (188,544 and 208,000) were already at full speed.
- **VA** peaks at 40,960, one full wave at its 8 blocks per SM.
  - At 1,000,000 policies the benchmark's chunk was 28,416 (269,198 policies/s), 8% below the peak. At the best
    chunk the speed-up would be 13.9× rather than 12.8×.
  - At 100,000 policies the chunk was 10,240 (151,518 policies/s), about half the peak. That, not the larger
    book, is the main reason VA's speed-up rose from 6.9× at 100,000 policies to 12.8× at 1,000,000.
- **Route b** uses a fixed chunk of 65,536, already past a full wave for every model. Its VA kernel is simply
  slower: 6.640 s, against route a's 3.715 s.

**Run-to-run variation.** Route a picks its chunk from one trial launch of 8,192 policies, without warming the
kernel up first, aiming for 0.25 s per launch. The actual launches took at most 0.17 s, and the chosen chunk varies
between runs:
- VA float32: 6,272 to 34,944 across the runs here.
- The rerun at 100,000 policies gave:
  - VA float32 0.997 s (chunk 6,272), against 0.660 s in the benchmark;
  - VA float64 1.323 s (chunk 16,512), against 0.914 s (chunk 8,704);
  - MYGA float64 0.436 s (chunk 37,248), against 0.631 s (chunk 11,136). This would raise MYGA's float64
    speed-up at 100,000 policies from 2.5× to about 3.6×.
- During the rerun the GPU was at 76–85 °C and ran at up to 1,935 of 2,100 MHz under load, with the software power
  cap reported in some samples. Clocks were not logged during the benchmark itself.

Single-run timings in this report are therefore uncertain by up to about 50%, most of all for VA and for float64.
The MYGA and ULSG float32 results at 1,000,000 policies were reproduced within a few per cent.
