# Julia and C# native actuarial study

## Workload and source coverage

Both engines project the same 14 MYGA, nine ULSG and 23 VA model points and their original scenarios. The reference sets contain 110,880, 102,195 and 338,100 monthly values, respectively. The timing books repeat those points 11,200, 9,000 and 6,647 times. A 256-policy book exercises the same formula and output set using shorter repeats. The native ports include the policy and contract stages, premium and benefit mechanics, guarantee and reserve-related outputs, expense and cash-flow ledgers, and checks from the scalar projections. The supplemental fixture retains opening MYGA tax basis and product metadata. Native typed tables and generic series queries cover the scalar model and tabulation requirements. The pilot scope has no nested projections or modelx space inheritance.

### Formula authoring examples

**MYGA opening tax basis.** The original month-end recursion starts from the model-point tax basis and rolls forward by the non-taxable portion of a withdrawal. Julia expresses it as an ordinary recurrence with a typed return. The C# model expresses the same calculation with a typed method and native scalar lookups. Both use the contract date carried in the model with a separate opening basis for in-force points.

```python
# Original modelx expression
opening = tax_basis_pp(t - 1) if t > t_entry() else tax_basis_pp_init()
return opening - (wd_pp(t) - taxable_wd_pp(t))
```

```julia
@cell function tax_basis_pp(t)::Float64
    is_active(t) || return 0.0
    opening = t > t_entry() ? tax_basis_pp(t - 1) : tax_basis_pp_init()
    return opening - (wd_pp(t) - taxable_wd_pp(t))
end
```

```csharp
[Cell("tax_basis_pp")]
public double TaxBasisPp(long month)
{
    if (!IsActive(month)) return 0;
    double opening = month > TEntry() ? TaxBasisPp(month - 1) : TaxBasisPpInit();
    return opening - (WdPp(month) - TaxableWdPp(month));
}
```

**ULSG shadow account.** The original effective-rate conversion uses `(1 + annual) ** (1 / 12) - 1`. The Julia definition now uses `expm1(log1p(sg_rate_ann) / 12)`. C# uses `double.ExpM1(double.LogP1(rate) / 12.0)` on the host. Its ILGPU lowering uses the pilot's compensated logarithm and exponential forms. This preserves the small monthly credit when working in FP32. The C# device host check's worst ULSG per-policy state error fell from 0.482% to 0.0129% of peak state. The pilot threshold is 0.1%.

**VA end-of-month subaccounts.** The original `sa_pp` repeated the opening, premium, withdrawal and investment steps that `sa_pp_at(t, i, BEF_FEE)` already provided. Both native ports now read that stage and apply the remaining pro-rata contract charge. The method signatures retain the subaccount key, which makes the independently editable stages accessible during recursive evaluation.

## Compiler architecture

| | Julia | C# |
|---|---|---|
| Source | `@cells` reads a block of ordinary Julia functions with declared scalar returns. It adds policy and cache arguments as native expressions. | `[Cell]` marks ordinary typed methods. Roslyn resolves calls to Cell symbols via `IOperation`, and builds control-flow graphs for inspection. |
| Dependency inspection | The macro reports invariant reads, same-month references, fixed offsets and keyed expressions from native syntax. `inspect` exposes specialised Julia typed IR for a selected Cell. | The semantic model identifies actual overloads and symbols. The analyser records same-month, fixed-offset, invariant and keyed reads. |
| In-memory compilation | Julia defines the methods directly in a module. LLVM compiles the specialised methods on first use. A compatible source edit installs changed native method bodies. | Roslyn emits IL to a stream. An in-memory collectible assembly load context hosts each source revision, and RyuJIT produces native code on first use. |
| GPU | The device macro reuses the native expressions under a device policy type. CUDA.jl compiles the dispatch and replay kernel through LLVM NVPTX. | A Roslyn rewriter emits typed device methods and device-compatible table access. ILGPU compiles the dispatch and replay kernel to PTX. |
| Reusable production output | A workload-precompiled `.ji` and `.so` package snapshot skips most warmup compilation in a fresh process. | A saved managed DLL starts without Roslyn. Its native method code is produced by the runtime JIT. |

A recursive run records each reachable Cell and argument tuple in completion order along with the ordered reads made by its body. That order already accounts for same-month dependency chains, known previous-month values, ULSG look-ahead, and VA's stages and subaccounts. One-use outputs are written at their recorded publication step. A last-use pass assigns reusable scalar slots and keeps values across as many logical months as callers require. A policy invariant appears once, and unreachable Cell instances never enter the plan. No model export, Python AST, shared schedule format, graph-wide type inference or static time-shift optimiser is required.

For one encountered policy shape, recording and slot allocation take expected `O(V + E + Q)` time and space for `V` evaluated Cell instances, `E` reads and `Q` output positions. Replay performs `O(V + E + Q)` work with scratch space proportional to peak live values. It retains the plan itself, proportional to the unrolled graph. It therefore trades small per-policy scratch buffers for large read and step tables. This is a real limitation in VA, whose shipped policies require about 1.4 million scheduled Cell evaluations and up to 1,094 live slots. Plan cost is paid again for a new book, new dependency structure or changed branch shape. The loop parallelises independent policies with per-worker CPU storage or one policy per device lane. It keeps the ordered-read and horizon checks during execution.

This differs from the original pilot's generated straight-line month blocks, which resolve slots and order at generation time and repeat a compact block. Full time retiming and static register allocation belong to that representation. The replay PoC removes that compiler complexity, and the per-cell dispatch and plan bandwidth remain visible in execution. Roslyn's control-flow analysis and Julia's typed IR were useful for understanding boundaries. The native compiler remains responsible for scalar inference and machine code, and neither tool supplies a whole-policy actuarial schedule automatically.

## Integration and deployment assessment

| Capability | Julia | C# |
|---|---|---|
| Data handling | Tables.jl and DataFrames.jl with CSV.jl or Arrow.jl suit analysis workflows and native array projection. | Typed records and spans provide the native projection boundary. CsvHelper, Arrow for .NET, or existing application ingestion can populate it. |
| Database | DBInterface with drivers such as LibPQ, ODBC or SQLite provides database access. | ADO.NET, Microsoft.Data.SqlClient and Npgsql provide typed access. EF Core is available when object mapping is useful. |
| Interactive dashboards | A persistent Julia process can power Pluto, Makie or HTTP-based applications. Julia methods can be called directly in a notebook. | A persistent model service can sit behind ASP.NET Core, Blazor, or an existing reporting client. The JSON-lines session supplies a small integration surface. |
| Deployment | Pin Julia, packages and CPU target. Precompile the workload and deploy the cached package alongside the model snapshot. | Deploy the host and its runtime with the managed model DLL. A separately built NativeAOT host would require a design for hosting dynamic models or a separate static deployment target. |

The PoC exercises fixture loading, live updates and fresh-process reload. Database and dashboard integrations are platform assessments.

## Interpreting the measurements

The retained JSON-lines journals record wall time, registration or Roslyn analysis, loop-plan construction, cold passes, warm samples and peak process RSS. Julia `@timed` and .NET `JitInfo` report JIT work separately. Compilation that happens during trace recording is included in the plan wall time and shown as compilation within that phase. Multithreaded compilation accounting can sum across threads. The GPU driver records static upload, kernel-only and end-to-end times when a device is available. Its allocation metric counts named data buffers and does not include driver, context or allocator reservations.

The cloud measurements used an AMD EPYC 9V74 under a two-CPU cgroup quota, Julia 1.13.4 and .NET 10.0.16. Several benchmark and compilation jobs shared the quota, so small throughput differences and worker scaling are inconclusive. The historical laptop used a Ryzen 7 5800H with an RTX 3070, eight CPU workers at its parallel point, and much larger GPU books. Its GPU performance remains historical evidence. Do not convert the laptop-to-cloud differences into a speedup claim.

The original laptop single-worker timing-book throughput in policies per second was 2,863 / 2,038 / 1,536 for Julia and 3,127 / 2,212 / 1,676 for .NET, in MYGA / ULSG / VA order. The laptop C# optimisation study measured much larger returns from invariant math caching for MYGA and ULSG than for VA. Its VA profile placed 75.2% of the measured CPU samples in the 175-cell generated month path. Both new engines reuse policy and year-keyed factors and slot liveness. The VA subaccount refactor removes duplicated arithmetic within the same monthly workload. The original pilot and native replay still have different loop structures, so a change in throughput between them measures the architecture as a whole. [Laptop benchmark](../gpu-pilot/backends/results-laptop/summary-full.md) · [C# profiling](../gpu-pilot/backends/results-laptop/dotnet-diagnostic/SUMMARY.md) · [C# optimisation experiments](../gpu-pilot/backends/results-laptop/dotnet-speed/SUMMARY.md)

The Julia/Codon study measured 22.70 s of Julia first-pass compilation with automatic inlining, followed by a 7.46 s warm VA timing-book pass. Forced inlining moved these to 99.80 s and 1.79 s. In this study Julia compiles smaller Cell bodies and deliberately avoids forcing a giant month block inline. It still pays for the initial specialisation of the complete reachable model. Method replacement and workload precompilation address distinct parts of that cost. C# emits a product assembly for a new formula revision and avoids re-emission on a cached revert. It relies on normal RyuJIT inlining and measures native JIT in the first run. [Previous interactive study](../interactive-poc/REPORT.md)

[Measured results and platform recommendation](results/summary.md)
