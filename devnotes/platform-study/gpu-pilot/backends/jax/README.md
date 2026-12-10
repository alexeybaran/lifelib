# JAX back end

The JAX entry of the back-end pilot (`backends/BACKEND-TASK.md`). Results and discussion: `REPORT.md`.

| file | what |
|---|---|
| `run.sh` | the common commands (`loop-build`, `loop-run`, `gpu-build`, `gpu-run`, `gpu-check-cpu`, `gpu-routes`) and `data-prep MODEL OUT` |
| `setup.sh` | installs pinned JAX into `.venv` (`PILOT_JAX_CUDA=auto|cuda13|cuda12|cpu`; auto picks cuda13 when `nvidia-smi` sees a GPU) |
| `constraints.txt` | the pinned versions of every package `setup.sh` may install |
| `gen.py` | generator: `schedule/<model>.json` → Python/JAX source, one function per body, per precision (`build/gen/`) |
| `rt.py` | run-time helpers of the generated code: built-ins, checked indices, rings, flag events |
| `jaxrun.py` | the driver: book materialisation, the chunk program (constants, `lax.scan` over the months, float64 totals), CPU workers, GPU chunk calibration, the commands |
| `nested.py` | schedules with item levels (DV01): the policy level, then the valuation level over 13 curves × C policies per close; the host report |
| `data_layer.py` | `data-prep`: the stored models' `Data` formulas under a memoising evaluator (no modelx); writes every schedule field |
| `aot_sm86.py` | compiles the GPU program for an RTX 3070 Laptop GPU (sm_86) without a GPU and reports PTX registers and spills (needs `jax[cuda13]`, no driver) |
| `rtx3070_laptop.txtpb` | the device description used by `aot_sm86.py` |

Models: `myga`, `ulsg`, `va`, `dv01_25bp` (scored DV01), `dv01` (1 bp). Books: `shipped`, `timing` (`twins1050` for DV01), N.

Environment variables (besides the common `PILOT_REPS`, `PILOT_BUILD_DIR`):
- `PILOT_JAX_PLATFORM` (`cuda` by default for `gpu-run`; `cpu` runs the GPU program on the CPU device);
- `PILOT_JAX_CPU_CHUNK` (CPU loop chunk per worker, default 512);
- `PILOT_JAX_SORT` (CPU loop form: book ordered by horizon, default 1) and `PILOT_JAX_DYN_MONTHS` (CPU loop form: month loop to each chunk's longest horizon, default 1);
- `PILOT_JAX_GATHER_MODE` (`clip` by default; `promise_in_bounds` was measured without gain); `PILOT_JAX_GUARD_FREE=1` (month step without range masks where every lane is in range; off, it loses on VA); `PILOT_JAX_CPU_OFFSET` (first core to pin to);
- `PILOT_JAX_CACHE=1` (XLA persistent compilation cache in `build/xla-cache`; off by default);
- `PILOT_JAX_AOT_PYTHON` (a Python with `jax[cuda13]` for the sm_86 check of `gpu-check-cpu`);
- `PILOT_JAX_DEVICE_BYTES` (device memory assumed by the chunk cap when the device does not report it);
- `PILOT_JAX_DATA` (the prepared data folder; default `build/data/<model>`, prepared on first use; `old` = the old folders); `PILOT_JAX_TOOLKIT` (the toolkit checkout);
- `PILOT_JAX_DV01_CHUNK` (DV01 CPU chunk per worker, default 128);
- `PILOT_JAX_NOFLAGS=1` (measurement only: drops the error flags; never for results).

Example, without a GPU:

```
./setup.sh                                   # CPU-only JAX when no GPU is visible
./run.sh loop-run va timing 4 f32 /tmp/out   # the loop form on 4 CPU workers
PILOT_JAX_PLATFORM=cpu ./run.sh gpu-run ulsg shipped mixed /tmp/out
./run.sh gpu-check-cpu myga f32
```
