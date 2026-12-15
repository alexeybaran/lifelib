# Julia and Codon PoC handover

This branch delivers the interactive actuarial model PoC for MYGA, ULSG and VA. It starts from lifelib commit `9786dece10b87b5c17a573eb98f1e4895248ac88` on `claude/loop-gpu-pilot`. The recursive runtime comes from the companion modelx benchmark toolkit at `cac62ffaca21f09b3815764fb4bd4c7c3d3231f7`.

## Where to start

- [README.md](README.md) contains toolchain setup, the interactive session protocol, production build and reload commands, and benchmark usage.
- [REPORT.md](REPORT.md) compares correctness, edit latency, compilation, and artifact reuse.
- [cloud-validation.json](results/cloud-validation.json) records the verified results and selected timings in a machine-readable form.
- [Retained output checks](results/retained-output-checks.md) contains the regression and precision checks run against the saved outputs.
- [Retained cloud outputs](results/retained-cloud-outputs.tar.gz) contains all saved model outputs and associated measurement and build metadata from the Cloud runs. Its embedded `OUTPUT-MANIFEST.json` records each file's original path, size, and SHA-256 digest. Generated source, compiler installations, platform-specific executables, package images, and replicated fixture inputs are reproducible build products.

Verify and extract the archive to a separate directory.

```sh
cd results
sha256sum --check SHA256SUMS
mkdir -p ../build/handover-results
tar -xzf retained-cloud-outputs.tar.gz -C ../build/handover-results
```

## Verified behavior

- All six FP64 recursive combinations reproduced the shipped outputs bit for bit. All six optimized CPU combinations passed the original FP64 checkers and the shipped FP32 precision checks.
- Both platforms passed assumption and formula edits on all three optimized CPU models, including restoration of the original compiled revision. Fresh-process CPU reload was verified for each product.
- Julia compiled the native CUDA.jl kernels to PTX in FP32 and FP64 for all three models. The official Codon 0.20.8 Linux build produced native GPU executables for the same matrix. Codon's CPU test of the device layout passed the MYGA shipped results.
- The Cloud machine lacked an NVIDIA device and driver. Device launches, GPU correctness, and GPU throughput require a hardware run. Code reuse across different optimized formula revisions also remains unproven.

## Where to edit and extend

- `julia/models/` and `codon/models/` contain the editable benchmark cells. Each language uses its own definitions for both recursive and optimized execution.
- `lowering.py` adapts the live formula expressions to the pilot scheduler. The existing ULSG and VA lowering adjustments have guards that flag edits needing a revised adjustment.
- `poc.py` exposes the lifecycle operations. `benchmark.py` writes command-level logs and JSONL metrics and invokes the pilot correctness and FP32 checks.
- The four changes outside this directory add injection points to the pilot scheduler and emitters. The existing exporter produced identical schedule dictionaries for MYGA, ULSG and VA during validation.

For the hardware comparison, run the benchmark on the same NVIDIA host for both platforms. Use the official GPU-enabled Codon compiler and CUDA libdevice. The README documents the environment variables for both. Compile-only results and the Codon CPU layout test are kept distinct from GPU execution.
