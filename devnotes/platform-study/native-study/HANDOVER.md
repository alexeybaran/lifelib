# Native Julia and C# handover

[README.md](README.md) contains setup and reproduction commands. [REPORT.md](REPORT.md) explains the experiment and the platform recommendation. [Measured runs](results) contains the data used in the assessment.

The six formula files are under [Julia models](julia/models) and [C# models](cs/models). Edit those files to change actuarial behaviour. GPU code comes from the same Cells. The compiler and driver need the selected input book and the small, row-aligned [supplement](fixtures) for the chosen product. The original benchmark fixtures and their checkers remain in `round2`.

Run `study.py demo` for the development lifecycle and `study.py audit` for the accounting identities. The published reference checker runs after a shipped or timing-book CPU projection. A fixed-size benchmark checks all aggregate outputs against the corresponding repeats of the shipped reference. The `pilot` command reruns the previous generated loop on the exact same selected book.

`study.py build` writes the CPU production artefacts below the chosen output directory. `study.py artifact` uses them in a fresh process. Keep Julia's package snapshot and its private depot together at the build path. Keep C#'s DLL alongside the compiled host and matching .NET runtime. Rebuild after accepting formula changes into a new production revision.

The offline CUDA builds produce PTX for sm_86 and both scalar precisions. CPU execution of the device formulas gives an additional arithmetic and dependency-order check. CUDA device execution, real GPU peak memory and production reuse of device binaries are open. Run the shipped and timing books on the same CUDA-capable system before ranking GPU throughput or approving precision for production.
