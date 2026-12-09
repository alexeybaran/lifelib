# GPU pilot on the laptop: report

Save a copy as `gpu/REPORT-WINDOWS.md` and fill it from `gpu/results-windows/results.md` and `results.json`.
Write only numbers that the run produced. Where a case failed, write `error` and quote the first line of its error
text (it is in results.json and in the Errors section of results.md). Leave out anything that identifies the person
or the machine beyond the CPU and GPU model, the driver and the versions.

## Machine and run

| item | value |
|---|---|
| CPU model, logical CPUs | |
| GPU, VRAM, driver, CUDA version reported by nvidia-smi | |
| Windows version | |
| on mains / power plan or power mode | |
| Python, CuPy, NVRTC wheel, cuda-bindings versions | |
| .NET SDK version, ILGPU and ILGPU.Algorithms versions | 10.0.405, 1.5.3 (unless changed) |
| run command(s) | |
| total run time | |
| anything else running, thermal throttling noticed | |

## Results

One table per model. The times cover the calculation of the whole book, in seconds: best of the timed runs after a
warm-up.
- **Policies/s:** policies divided by that time.
- **GPU columns:** kernel time only. Transfers and compile are in the next section.
- **Speed-up:** all-cores CPU loop time divided by GPU time, for the same model and book size. For float32 it is
  still against the CPU float64 loop; the CPU forms are float64 only.
- **Correctness:** `pass` (within the model's tolerance of the expected totals) or, for float32, the largest
  relative difference.

### MYGA (timing book: 11,200 policies)

| policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | CPU all cores pol/s | GPU a pol/s | GPU b pol/s | speed-up a | speed-up b | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 11,200 | float64 | | | | | | | | | | | |
| 11,200 | float32 | – | – | – | | | – | | | | | – / max rel … / max rel … |
| 100,000 | float64 | | | | | | | | | | | |
| 100,000 | float32 | – | – | – | | | – | | | | | |
| 1,000,000 | float64 | | | – | | | | | | | | |
| 1,000,000 | float32 | – | – | – | | | – | | | | | |

### ULSG (timing book: 9,000 policies)

| policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | CPU all cores pol/s | GPU a pol/s | GPU b pol/s | speed-up a | speed-up b | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 9,000 | float64 | | | | | | | | | | | |
| 9,000 | float32 | – | – | – | | | – | | | | | |
| 100,000 | float64 | | | | | | | | | | | |
| 100,000 | float32 | – | – | – | | | – | | | | | |
| 1,000,000 | float64 | | | – | | | | | | | | |
| 1,000,000 | float32 | – | – | – | | | – | | | | | |

### VA (timing book: 6,647 policies)

| policies | precision | CPU loop 1 thread s | CPU loop all cores s | CPU recursive all cores s | GPU a (CuPy) s | GPU b (ILGPU) s | CPU all cores pol/s | GPU a pol/s | GPU b pol/s | speed-up a | speed-up b | correctness CPU / a / b |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6,647 | float64 | | | | | | | | | | | |
| 6,647 | float32 | – | – | – | | | – | | | | | |
| 100,000 | float64 | | | | | | | | | | | |
| 100,000 | float32 | – | – | – | | | – | | | | | |
| 1,000,000 | float64 | | | – | | | | | | | | |
| 1,000,000 | float32 | – | – | – | | | – | | | | | |

The recursive form is not run at 1,000,000 policies, because its memo of every cell and month per policy makes it
slow. The runner leaves it out above 100,000.

## Compile, transfers and device memory

Copy the "Compile, transfers and device memory" table from results.md:
- **Route a:** compile is NVRTC, and host-to-device is the book upload.
- **Route b:** compile is ILGPU's kernel load (IL to PTX plus module load), and host-to-device is the Book's
  allocation and copy.
- **Both routes:** device-to-host is the copy of the monthly totals only. The per-policy results stay on the device.

| model | policies | precision | route | compile s | host-to-device s | kernel s | device-to-host s | chunk | device data MB | peak device allocation MB |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |

Build cost per form. The runner records these under `builds` in results.json:

| model | C# loop build s | C# recursive build s | route a generate s | route b generate + dotnet build s |
|---|---|---|---|---|
| MYGA | | | | |
| ULSG | | | | |
| VA | | | | |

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

## Findings

- GPU against the all-cores CPU, per model, at 1,000,000 policies:
- float32 against float64: speed and largest relative difference:
- Route a against route b:
- Compile and transfer costs against kernel time:
- Anything that failed, and its error text:
- Observations: clocks, throttling, the watchdog, battery:
