# Ecosystem and AI-assisted development for candidate actuarial/ALM platform languages (C/C++, Rust, Julia, .NET/C#, Codon; Python control plane) — status at 11 December 2026

How these notes were made: version numbers and release dates come from direct queries to the package registries on 11 Dec 2026: PyPI JSON API, crates.io API, NuGet v3 API, and the Julia General registry `Versions.toml` files. The Julia registry does not record dates, so Julia entries give the version only. README, licence and changelog text was read from raw.githubusercontent.com. The GitHub API, arxiv.org, swebench.com and aider.chat could not be reached from this session (blocked by its network). Paper results therefore come from search-engine extracts of those papers and are marked as such. If a statement is labelled "background knowledge", it was not re-verified in this session and should be checked before it is relied on.

## A1. Asset and derivative pricing libraries; reusability for multi-period ALM projection

### Takeaway
QuantLib (C++, BSD-3) is still the only broad, actively maintained open-source fixed-income library. Version 1.44 was released in October 2026 and 1.45 is in development. It is reached natively from C++ and through SWIG bindings from Python, C#, Java, Scala and R. ORE (Modified BSD) extends it with simulation and XVA, and QLNet is an independent C# port with recent preview releases. Rust (RustQuant, last crate release Nov 2024) and Julia (FinanceModels.jl, QuantLib.jl 0.1.1) are much thinner. For ABS/MBS waterfalls, the only real open-source option is AbsBox/Hastructure, written in Haskell and reached over REST. Every candidate other than C++ reaches QuantLib-grade pricing only through another runtime.

### Cited Findings
**QuantLib (C++)**
- QuantLib Python wheel `QuantLib` 1.44 was uploaded on 2026-10-13 under BSD-3-Clause — [PyPI QuantLib](https://pypi.org/project/QuantLib/)
- The master-branch changelog already has a "Changes for QuantLib 1.45" heading. It deprecates `JointStochasticProcess` for removal "probably release 1.50" — [QuantLib News.md](https://raw.githubusercontent.com/lballabio/QuantLib/master/News.md)
- QuantLib 1.44 notes:
  - equity total return swaps gain periodic equity payments;
  - Boost `any`/`optional` can no longer be selected (std only);
  - features deprecated in 1.39 are removed, and new deprecations (MakeOIS, MakeVanillaSwap and MakeCms constructors, `ext::optional` aliases) are targeted for 1.49;
  - "still able to test this release with Visual C++ 2017", which may not hold for future releases.
  
  Source: [QuantLib News.md](https://raw.githubusercontent.com/lballabio/QuantLib/master/News.md). Inference: the deprecation-then-removal cycle runs about 5 releases (roughly 2.5 years at about 4 releases a year), so generated code that targets QuantLib has to track API churn.
- QuantLib-SWIG "provides the means to use QuantLib from a number of languages; currently their list includes Python, C#, Java, Scala and R." Julia and Rust are not on that list — [QuantLib-SWIG README](https://raw.githubusercontent.com/lballabio/QuantLib-SWIG/master/README.md)
- I did not re-verify QuantLib's instrument scope this session. Background knowledge says it covers fixed/floating/amortising/callable bonds, vanilla and OIS swaps, cross-currency basis swap rate helpers, FX forwards, and multi-curve bootstrapping, and has no ABS/MBS cash-flow waterfall engine. The 1.44 notes add no ABS functionality — [QuantLib News.md](https://raw.githubusercontent.com/lballabio/QuantLib/master/News.md)

**ORE (Open Source Risk Engine)**
- ORE provides "contemporary risk analytics and value adjustments (XVAs)", trade and market data interfaces (API and XML), and "simple application launchers in Excel, LibreOffice, Python, Jupyter". It "is based on QuantLib … and it extends QuantLib in terms of simulation models, financial instruments and pricing engines". The licence is Modified BSD and Acadia Inc is the sponsor — [ORE README](https://raw.githubusercontent.com/OpenSourceRisk/Engine/master/README.md)
- The Python package `open-source-risk-engine` 1.8.18.0 was uploaded on 2026-12-02 — [PyPI open-source-risk-engine](https://pypi.org/project/open-source-risk-engine/)

**QLNet (C#)**
- QLNet is "a financial library written in C# derived primarily from its C++ counterpart, Quantlib" and "also contains new developments on the bond market like MBS, Amortized Cost, PSA Curve and others" — [QLNet README](https://raw.githubusercontent.com/amaggiulli/QLNet/develop/README.md)
- NuGet shows 1.13.3-preview.26/.28/.29 published 2026-12-07 to 2026-12-08, targeting net10.0 and .NETStandard2.0. A "17.0.0" entry carries the placeholder date 1900-01-01, which suggests an unlisted or aberrant version (my interpretation) — [NuGet QLNet](https://www.nuget.org/packages/QLNet). Conclusion: actively maintained, but recent builds are previews and the last stable 1.13.x has not been re-verified.

**Rust**
- `RustQuant`: the last crates.io release is 0.3.1, dated 2024-11-19, with about 107k downloads — [crates.io RustQuant](https://crates.io/crates/RustQuant). Its README lists modules for autodiff (AAD), cashflows, data (curves/term structures, Parquet I/O), instruments ("Bonds, Options … Future additions will include swaps, futures, CDSs"), math and models (short-rate, Brownian motion). Dual MIT/Apache-2.0 licence — [RustQuant README](https://raw.githubusercontent.com/avhz/RustQuant/main/README.md). No crate release in more than two years means a dormant release cadence.
- The crate `quantlib` 0.1.0 dates from 2020-03-24 and has about 3.4k downloads, so it is abandoned — [crates.io quantlib](https://crates.io/crates/quantlib)
- There is no official QuantLib Rust binding. QuantLib-SWIG's language list has no Rust — [QuantLib-SWIG README](https://raw.githubusercontent.com/lballabio/QuantLib-SWIG/master/README.md)

**Julia**
- FinanceModels.jl is at 7.6.0 and FinanceCore.jl at 3.2.0 — [General registry FinanceModels](https://raw.githubusercontent.com/JuliaRegistries/General/master/F/FinanceModels/Versions.toml); [FinanceCore](https://raw.githubusercontent.com/JuliaRegistries/General/master/F/FinanceCore/Versions.toml). FinanceModels fits yield models (for example `fit(Spline.Linear(), ZCBYield(...))`), and "the models can be used to project contracts through time: most basically as a series of cashflows" — [FinanceModels README](https://raw.githubusercontent.com/JuliaActuary/FinanceModels.jl/master/README.md)
- QuantLib.jl (pazzo83) is a separate native-Julia partial port at registry version 0.1.1 — [General registry QuantLib](https://raw.githubusercontent.com/JuliaRegistries/General/master/Q/QuantLib/Versions.toml), [Package.toml](https://raw.githubusercontent.com/JuliaRegistries/General/master/Q/QuantLib/Package.toml). A 0.1.x version suggests experimental status. The last commit date could not be checked because the GitHub API was blocked.
- Miletus.jl (JuliaComputing repo) is at registry version 1.2.1 — [General registry Miletus](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Miletus/Versions.toml), [Package.toml](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Miletus/Package.toml)

**Structured credit / ABS**
- Hastructure is written in Haskell. It does "cashflow projection for deal/transactions described in either Haskell structure or JSON via RESTful Service", with deal components such as bonds, assets, accounts, waterfall, trigger and fees, plus pool performance and interest-rate assumptions. Its outputs are bond/account/fee cash flows and bond pricing. It ships as a Docker image (`yellowbean/hastructure`), and integration with "Java/C#/C++/JavaScript/Python" is through REST — [Hastructure README](https://raw.githubusercontent.com/yellowbean/Hastructure/master/README.md)
- AbsBox is the Python front end: version 0.52.8 on PyPI, uploaded 2026-10-11, Apache licence — [PyPI absbox](https://pypi.org/project/absbox/). Supported assets include residential mortgages, ARMs, IO/PO and balloon mortgages, auto loans, corporate loans and leases (CMBS), and it describes a "human readable waterfall" — [AbsBox README](https://raw.githubusercontent.com/yellowbean/AbsBox/main/README.md)

### Inferences
- For multi-period ALM, the reusable parts of QuantLib and ORE are mainly cash-flow generation (schedules, coupons, amortisation), curve objects and point-in-time pricing engines. Projecting a portfolio forward through time under stochastic scenarios has to be written by the user. ORE's simulation/XVA framework, which is built for exposure simulation, comes closest. FinanceModels.jl explicitly supports projecting contracts as cash-flow series, which matches ALM use more closely, but its instrument scope is narrow.
- Native access by language: C++ gets QuantLib/ORE natively. Python gets them through SWIG wheels. C# gets them either through the QuantLib-SWIG C# binding or through QLNet, an independent port that also covers MBS/PSA. Julia and Rust have no maintained QuantLib binding, so they would need their own C++ wrapper or a call out to Python. Codon would reach QuantLib only through its Python interop (CPython runtime) or C FFI.
- ABS/MBS: Hastructure is a separate Haskell service. Any candidate would call it over HTTP/JSON, or the waterfall logic would be generated natively. For a bulk ALM run, the per-deal HTTP round-trip makes it most suitable for portfolio-level asset cash-flow generation that is cached per scenario.

### Gaps
- QuantLib 1.44's exact instrument list (cross-currency swap pricing engines, callable-bond engines) was not re-verified from documentation.
- The QLNet GitHub last-commit date and the meaning of the NuGet "17.0.0" entry were not verified (GitHub API blocked).
- A dedicated open-source prepayment/default model library (for example PSA/CPR/SDA curves outside QLNet and AbsBox) was not found in the time available.
- The scope of the ORE 1.8.18 release notes was not read.

## A2. Actuarial libraries, mortality tables and economic scenario generators

### Takeaway
Open-source actuarial modelling sits almost entirely in Python (lifelib/modelx, cashflower, heavylight, pyliferisk) and Julia (JuliaActuary). Both are actively released in 2026. C++, Rust and .NET have no comparable open-source actuarial libraries that I found. The regulatory US ESG (NAIC GOES, prescribed from the 2026 Valuation Manual) is Conning's GEMS calibration delivered as scenario files. It is not an open-source library.

### Cited Findings
- lifelib 0.17.6 was uploaded on 2026-12-05 under the MIT licence and describes itself as "a collection of open-source life actuarial models written in Python" — [PyPI lifelib](https://pypi.org/project/lifelib/); [lifelib README](https://raw.githubusercontent.com/lifelib-dev/lifelib/main/README.rst)
- modelx 0.33.0 was uploaded on 2026-09-05 under LGPLv3 — [PyPI modelx](https://pypi.org/project/modelx/)
- cashflower 0.10.9 ("Framework for actuarial cash flow models") was uploaded on 2026-10-12 — [PyPI cashflower](https://pypi.org/project/cashflower/)
- heavylight 1.0.11 was uploaded on 2026-03-01. It is a "lightweight actuarial modelling framework", a single script that "only depends on pandas and numpy" — [PyPI heavylight](https://pypi.org/project/heavylight/); [heavylight README](https://raw.githubusercontent.com/lewisfogden/heavylight/main/README.md)
- pyliferisk 1.13.0 was uploaded on 2026-11-11 under GPL-3.0-or-later — [PyPI pyliferisk](https://pypi.org/project/pyliferisk/). The GPL licence matters for embedding.
- pymort 2.0.1 dates from 2024-03-23, so it has had no release for about 2.7 years — [PyPI pymort](https://pypi.org/project/pymort/)
- JuliaActuary versions: MortalityTables.jl 3.0.0, LifeContingencies.jl 3.0.0, ActuaryUtilities.jl 6.1.0, EconomicScenarioGenerators.jl 0.7.0 — [General registry MortalityTables](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/MortalityTables/Versions.toml), [LifeContingencies](https://raw.githubusercontent.com/JuliaRegistries/General/master/L/LifeContingencies/Versions.toml), [ActuaryUtilities](https://raw.githubusercontent.com/JuliaRegistries/General/master/A/ActuaryUtilities/Versions.toml), [EconomicScenarioGenerators](https://raw.githubusercontent.com/JuliaRegistries/General/master/E/EconomicScenarioGenerators/Versions.toml)
- EconomicScenarioGenerators.jl is in "Maintenance mode": "prefer FinanceModels.ShortRate.{Vasicek, CoxIngersollRoss, HullWhite} together with FinanceModels.simulate/pv_mc (FinanceModels ≥ 6) … EconomicScenarioGenerators.jl remains the home of Correlated — copula-correlated simulation across multiple models" — [ESG.jl README](https://raw.githubusercontent.com/JuliaActuary/EconomicScenarioGenerators.jl/master/README.md)
- NAIC GOES: Conning says the NAIC's reserve and capital calculations move from the Academy Interest Rate Generator to a custom calibration of Conning's GEMS software (GOES) under the 2026 Valuation Manual. Conning supplies the scenario files and offers desktop, browser and API versions of GEMS — [Conning NAIC GOES](https://www.conning.com/software-and-services/naic-goes); [naic.conning.com documentation](https://naic.conning.com/documentation)
- An exposed amendment allows companies to phase in the VM-20 Appendix 1 ESG requirements over 36 months from 1 Jan 2026 — [NAIC APF 2025-04](https://content.naic.org/sites/default/files/inline-files/APF%202025-04%20Economic%20Scenario%20Generator%2004072025.docx). NAIC GOES subgroup materials describe a SharePoint fallback for distributing the scenario files — [NAIC GOES Subgroup](https://content.naic.org/committees/a-e/generator-economic-scenarios-sg)

### Inferences
- Python and Julia are the only candidates that can reuse open-source actuarial building blocks. A C++, Rust, C# or Codon engine would re-implement commutation, decrement and mortality-table logic, which is not hard for generated code, and would load SOA tables (mort.soa.org XTbML) through Python/Julia or through its own parser.
- Codon can compile only pure-Python numeric code. lifelib/modelx models depend on the modelx runtime and pandas, so they are not directly Codon-compilable (background knowledge about Codon's limited pandas support; not verified this session).
- GOES scenarios arrive as files. Every candidate can ingest them, ideally after conversion to Parquet/Arrow once, so the ESG is language-neutral. Open-source ESG choices are JuliaActuary (Julia) or self-written ones.

### Gaps
- The MortalityTables.jl README was fetched, but the mort.soa.org reference was not extracted. Table-source coverage was not re-verified.
- No open-source actuarial library in C++, Rust or .NET was found; the search was limited and not exhaustive.
- The GOES 2026 file format and download URL were not confirmed.

## A3. Optimisation solvers and modelling layers

### Takeaway
HiGHS (MIT; LP, convex QP, MIP) is the default open-source choice and is fully current in December 2026 across Python, C#, Julia and Rust. SCIP is now Apache-2.0. Clarabel (Apache-2.0, conic) is native in Rust and Julia. First-class algebraic modelling layers exist in Julia (JuMP 1.32.1) and Python (CVXPY 1.9.4, Pyomo, OR-Tools). Rust has good_lp, and C++ and C# mostly have solver-specific APIs.

### Cited Findings
- HiGHS solves LP, convex QP ("Q must be positive semi-definite") and MIP. It is written in C++ with some C and has no third-party dependencies. Interfaces exist for C, C#, Fortran and Python, and the licence is MIT. The HiPO interior-point extras (`highspy-extras`) are Apache 2.0 — [HiGHS README](https://raw.githubusercontent.com/ERGO-Code/HiGHS/master/README.md)
- Current HiGHS releases by language:
  - `highspy` 1.16.1, uploaded 2026-12-02 (MIT) — [PyPI highspy](https://pypi.org/project/highspy/);
  - NuGet `Highs.Native` 1.16.1, published 2026-12-02 (MIT) — [NuGet Highs.Native](https://www.nuget.org/packages/Highs.Native);
  - HiGHS.jl 1.29.0 — [General registry HiGHS](https://raw.githubusercontent.com/JuliaRegistries/General/master/H/HiGHS/Versions.toml);
  - Rust crate `highs` 2.4.0, dated 2026-07-09 — [crates.io highs](https://crates.io/crates/highs);
  - Rust modelling crate `good_lp` 1.16.0, dated 2026-12-08 — [crates.io good_lp](https://crates.io/crates/good_lp)
- The SCIP repository LICENSE is Apache License 2.0 — [SCIP LICENSE](https://raw.githubusercontent.com/scipopt/scip/master/LICENSE). PySCIPOpt 6.3.0 was uploaded on 2026-10-11 under MIT — [PyPI pyscipopt](https://pypi.org/project/pyscipopt/). SCIP.jl is at 0.12.8 — [General registry SCIP](https://raw.githubusercontent.com/JuliaRegistries/General/master/S/SCIP/Versions.toml)
- Clarabel solves "LPs, QPs, SOCPs and SDPs … exponential, power cone and generalized power cone". It is native Rust with a Python interface and a separate Julia implementation, under Apache-2.0 — [Clarabel.rs README](https://raw.githubusercontent.com/oxfordcontrol/Clarabel.rs/main/README.md). Version 0.11.1 was released on 2025-06-11 on both PyPI and crates.io, so there has been no release for 18 months — [crates.io clarabel](https://crates.io/crates/clarabel); [PyPI clarabel](https://pypi.org/project/clarabel/). Clarabel.jl is also at 0.11.1 — [registry](https://raw.githubusercontent.com/JuliaRegistries/General/master/C/Clarabel/Versions.toml)
- OSQP: Python 1.1.3, uploaded 2026-06-12 (Apache-2.0) — [PyPI osqp](https://pypi.org/project/osqp/). Rust crate 1.0.1, dated 2025-04-21 — [crates.io osqp](https://crates.io/crates/osqp). OSQP.jl 0.8.1 — [registry](https://raw.githubusercontent.com/JuliaRegistries/General/master/O/OSQP/Versions.toml)
- Ipopt: cyipopt 1.7.0, uploaded 2026-04-20 (EPL-2.0) — [PyPI cyipopt](https://pypi.org/project/cyipopt/). Ipopt.jl 1.17.1 — [registry](https://raw.githubusercontent.com/JuliaRegistries/General/master/I/Ipopt/Versions.toml)
- OR-Tools: the last stable release is 9.15.6755 (2026-01-14), and 10.0.0rc1 was uploaded on 2026-11-25 (Apache 2.0) — [PyPI ortools](https://pypi.org/project/ortools/)
- CVXPY 1.9.4 was uploaded on 2026-11-28 (Apache-2.0) — [PyPI cvxpy](https://pypi.org/project/cvxpy/). JuMP is at 1.32.1 — [General registry JuMP](https://raw.githubusercontent.com/JuliaRegistries/General/master/J/JuMP/Versions.toml)

### Inferences
- First-class modelling layers: Julia (JuMP, solver-agnostic through MathOptInterface) and Python (CVXPY, Pyomo, OR-Tools' linear solver wrapper) are strongest. Rust has `good_lp` (LP/MIP) plus solver crates. C++ and C# mostly program solver APIs directly; OR-Tools provides C++ and C# modelling APIs (background knowledge). Codon would call the Python layers through CPython interop, which gives no speed benefit.
- For ALM uses (asset-allocation LP/QP, liability-matching MIPs, SAA reinvestment rules), HiGHS covers LP, QP and MIP across all candidates. Conic or nonlinear problems need Clarabel or Ipopt. Warm-starting the simplex basis in HiGHS between similar problems (for example consecutive projection periods) is supported in its API (background knowledge, not re-verified).
- Commercial solvers (Gurobi, CPLEX, Xpress, MOSEK) all have C, C++, Python, C# and Julia interfaces (background knowledge). Rust bindings are community-maintained.

### Gaps
- The HiGHS warm-start and MIP feature list (FEATURES.md was downloaded but not parsed in detail) and Pyomo's current version were not checked.
- The Rust highs crate is a community wrapper; its maintainer and coverage of the latest HiGHS were not checked.

## A4. Automatic differentiation

### Takeaway
Enzyme, which works on LLVM IR, gives AD to C/C++, Julia (Enzyme.jl 0.13.221), Rust and Fortran, and its papers cover CUDA/ROCm GPU kernels. In Rust it is now on nightly as `std::autodiff`, but it is still experimental and needs fat LTO and a flag. Julia has the most mature and varied AD stack (ForwardDiff 1.5.1, Enzyme, Mooncake, Zygote, DifferentiationInterface). Python has JAX 0.12.1. For DV01/KRD/CS01 on smooth projections, AD gives exact sensitivities. Discrete management actions (if/thresholds) make the function non-differentiable, so bump-and-revalue or smoothing is still needed there.

### Cited Findings
- Enzyme has "Julia bindings, Rust bindings, and Fortran bindings". Its cited papers include "Reverse-Mode Automatic Differentiation and Optimization of GPU Kernels via Enzyme" (keywords CUDA, ROCm) and work on AD of OpenMP, MPI and Julia tasks — [Enzyme README](https://raw.githubusercontent.com/EnzymeAD/Enzyme/main/Readme.md)
- Enzyme.jl is at registry version 0.13.221. The still-0.x version with a very high patch count shows rapid iteration — [General registry Enzyme](https://raw.githubusercontent.com/JuliaRegistries/General/master/E/Enzyme/Versions.toml)
- Rust: the Rust project goals page says "std::autodiff just got enabled in nightly". Continued maintenance of std::autodiff is a 2026 goal — [Rust project goals 2026 high-level ML](https://goals.rust-lang.org/2026/high-level-ml.html). The rustc dev guide says to install with `rustup +nightly component add enzyme`, and that "autodiff is still experimental", needing `lto="fat"` and `-Zautodiff=Enable` — [rustc-dev-guide autodiff installation](https://rustc-dev-guide.rust-lang.org/autodiff/installation.html); [core::autodiff nightly docs](https://doc.rust-lang.org/nightly/core/autodiff/index.html)
- The older Rust crates are stale: `enzyme` 0.4.0 dates from 2021-12-26 — [crates.io enzyme](https://crates.io/crates/enzyme) — and `autodiff` 0.7.0 from 2023-03-29 — [crates.io autodiff](https://crates.io/crates/autodiff). RustQuant includes its own AAD module — [RustQuant README](https://raw.githubusercontent.com/avhz/RustQuant/main/README.md)
- Julia AD versions: ForwardDiff 1.5.1, Mooncake 0.5.74, Zygote 0.7.22, DifferentiationInterface 0.7.22 — [ForwardDiff](https://raw.githubusercontent.com/JuliaRegistries/General/master/F/ForwardDiff/Versions.toml), [Mooncake](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Mooncake/Versions.toml), [Zygote](https://raw.githubusercontent.com/JuliaRegistries/General/master/Z/Zygote/Versions.toml), [DifferentiationInterface](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/DifferentiationInterface/Versions.toml)
- JAX 0.12.1 was uploaded on 2026-11-18 under Apache-2.0 — [PyPI jax](https://pypi.org/project/jax/)

### Inferences
- Maturity ranking for production AD in an ALM engine: Julia (ForwardDiff for few-input sensitivities such as KRD buckets, and Enzyme or Mooncake for reverse mode) > C++ (Enzyme or operator-overloading AAD tools such as CoDiPack, XAD or dco/c++; background knowledge) > Python/JAX (only if the engine is written in JAX) > Rust (nightly-only std::autodiff, or hand-rolled dual numbers) > C# (no mainstream AD; background knowledge) > Codon (no AD tooling found).
- Forward-mode dual numbers are trivial for an AI agent to generate in any language with operator overloading (C++, Rust, C#, Julia) for a small number of sensitivities (about 10 to 20 KRD buckets, one CS01). Reverse mode or Enzyme brings real gains only with many risk factors.
- Discontinuities (crediting-rate floors, dynamic lapse thresholds, rebalancing triggers, MIP-based reinvestment) produce zero or undefined derivatives. Standard practice (background knowledge) is to fall back to finite differences or use smoothed proxies for those components.

### Gaps
- CoDiPack, XAD and other C++ AAD tools were not queried for versions this session.
- Enzyme GPU maturity for production use (versus research papers) is not established beyond the README citations.
- No .NET AD library was assessed.

## A5. Data interchange and storage (Arrow, Parquet, DuckDB, Polars)

### Takeaway
Apache Arrow, Parquet and DuckDB are current in every candidate language, but not at the same pace. Python, Rust, Julia and C++ track releases quickly. .NET lags: Apache.Arrow NuGet is at 23.0.0 (May 2026) against pyarrow 26.0.1, and DuckDB.NET 2.x is still in preview. Polars is Rust-native, but its Rust crate is still 0.x while the Python package is at 2.x. Arrow's C Data Interface is the practical zero-copy handover from any native engine to Python.

### Cited Findings
- pyarrow 26.0.1 was uploaded on 2026-11-03 under Apache-2.0 — [PyPI pyarrow](https://pypi.org/project/pyarrow/)
- Rust `arrow` 60.2.0 was released on 2026-11-21 and has about 111.6M downloads — [crates.io arrow](https://crates.io/crates/arrow)
- .NET `Apache.Arrow` 23.0.0 was published on 2026-05-06 (Apache-2.0), with no release since — [NuGet Apache.Arrow](https://www.nuget.org/packages/Apache.Arrow)
- Julia Arrow.jl is at 2.8.1 — [General registry Arrow](https://raw.githubusercontent.com/JuliaRegistries/General/master/A/Arrow/Versions.toml)
- DuckDB is at 2.0.1 in Python (uploaded 2026-11-20) and in Julia — [PyPI duckdb](https://pypi.org/project/duckdb/); [registry DuckDB.jl](https://raw.githubusercontent.com/JuliaRegistries/General/master/D/DuckDB/Versions.toml). The Rust crate is `duckdb` 1.20001.0, dated 2026-11-20 (a version-encoding scheme for 2.0.1) — [crates.io duckdb](https://crates.io/crates/duckdb). .NET `DuckDB.NET.Data` 1.5.6.1 is the stable release (2026-10-15), with 2.0.1-preview.1 (2026-11-20), under MIT — [NuGet DuckDB.NET.Data](https://www.nuget.org/packages/DuckDB.NET.Data)
- Polars: Python 2.2.0, uploaded 2026-11-24 — [PyPI polars](https://pypi.org/project/polars/). The Rust crate is 0.55.2, dated 2026-08-06 — [crates.io polars](https://crates.io/crates/polars)
- Parquet.Net (pure .NET) is at 6.1.0 stable, with 6.1.1-pre.1 — [NuGet Parquet.Net](https://www.nuget.org/packages/Parquet.Net)
- ndarray 0.17.2 (2026-01-10) and faer 0.24.4 (2026-06-24) are Rust's numeric array and linear-algebra crates — [crates.io ndarray](https://crates.io/crates/ndarray); [crates.io faer](https://crates.io/crates/faer)

### Inferences
- Zero-copy handover pattern: the engine writes results into Arrow arrays and exports them through the Arrow C Data Interface (the ArrowArray/ArrowSchema structs, with PyCapsule `__arrow_c_array__`/`__arrow_c_stream__` on the Python side; background knowledge). Python then wraps them with pyarrow or Polars without copying. This works natively from C++ (Arrow C++ or nanoarrow), Rust (arrow-rs FFI, or pyo3-arrow) and Julia (Arrow.jl through PythonCall, or writing IPC). From .NET, the Arrow C Data Interface exists in Apache.Arrow (background knowledge), but the version lag suggests lower priority.
- For batch ALM runs, the simplest robust pattern for every candidate is to write Parquet or Arrow IPC files and query them with DuckDB or Polars from Python dashboards. The C-ABI zero-copy route is only worth it for interactive or in-process runs.
- Codon: no Arrow implementation was found. It would have to go through CPython interop or write raw buffers.

### Gaps
- Arrow C Data Interface support in .NET and Julia was not verified from current documentation.
- The Arrow C++ library version was not separately queried (pyarrow 26 implies Arrow C++ 26).
- Codon's Arrow/Parquet support was not found.

## A6. Dashboards, application layers and engine-to-Python integration; Excel integration

### Takeaway
Python dashboard frameworks (Dash, Streamlit, Panel, marimo, Shiny) all had releases in Oct–Dec 2026, and they are the natural front end. Each candidate engine connects to them through a mature binding:
- C++: nanobind 3.1 or pybind11 3.1
- Rust: PyO3 0.30 plus maturin 1.16
- Julia: juliacall/PythonCall 0.9.37
- .NET: pythonnet 3.2.1
- Codon: compiled extension, or `codon-jit` 0.5.8

C++ and Rust give the lightest deployment (a single wheel with no extra runtime). Julia and .NET embed a second runtime with startup/JIT and packaging costs. Native dashboard stacks also exist: Julia (Genie/Stipple, Pluto, Makie), Rust (Leptos, Tauri, egui) and .NET (Blazor).

### Cited Findings
- Python dashboards:
  - Dash 4.5.2 (2026-11-27, MIT) — [PyPI dash](https://pypi.org/project/dash/)
  - Streamlit 1.68.0 (2026-12-01, Apache-2.0) — [PyPI streamlit](https://pypi.org/project/streamlit/)
  - Panel 1.11.2 (2026-12-01, BSD) — [PyPI panel](https://pypi.org/project/panel/)
  - marimo 0.26.1 (2026-12-03, Apache-2.0) — [PyPI marimo](https://pypi.org/project/marimo/)
  - Shiny for Python 1.9.0 (2026-10-29, MIT) — [PyPI shiny](https://pypi.org/project/shiny/)
- Julia: Pluto 1.1.0, Genie 6.4.1, Stipple 1.3.2, Makie 0.24.17 — [Pluto](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/Pluto/Versions.toml), [Genie](https://raw.githubusercontent.com/JuliaRegistries/General/master/G/Genie/Versions.toml), [Stipple](https://raw.githubusercontent.com/JuliaRegistries/General/master/S/Stipple/Versions.toml), [Makie](https://raw.githubusercontent.com/JuliaRegistries/General/master/M/Makie/Versions.toml)
- Rust UI: Leptos 0.8.23 (2026-12-04), Tauri 2.13.0 (2026-11-28), egui 0.38.0 (2026-12-01) — [crates.io leptos](https://crates.io/crates/leptos), [tauri](https://crates.io/crates/tauri), [egui](https://crates.io/crates/egui)
- Bindings:
  - nanobind 3.1.0 (2026-09-18) — [PyPI nanobind](https://pypi.org/project/nanobind/)
  - pybind11 3.1.0 (2026-08-06, BSD-3-Clause) — [PyPI pybind11](https://pypi.org/project/pybind11/)
  - PyO3 0.30.1 (2026-10-14; about 333M downloads) — [crates.io pyo3](https://crates.io/crates/pyo3)
  - maturin 1.16.0 (2026-10-29, MIT OR Apache-2.0) — [PyPI maturin](https://pypi.org/project/maturin/)
  - juliacall 0.9.37 (2026-10-19), with matching PythonCall.jl 0.9.37 — [PyPI juliacall](https://pypi.org/project/juliacall/); [registry PythonCall](https://raw.githubusercontent.com/JuliaRegistries/General/master/P/PythonCall/Versions.toml)
  - pythonnet 3.2.1 (2026-10-08, MIT; also on NuGet) — [PyPI pythonnet](https://pypi.org/project/pythonnet/); [NuGet pythonnet](https://www.nuget.org/packages/pythonnet)
- Codon: the repository LICENSE is Apache 2.0 — [Codon LICENSE](https://raw.githubusercontent.com/exaloop/codon/develop/LICENSE). Exaloop's blog says Codon moved from the Business Source License to Apache-2.0 in 2025 — [Exaloop "Codon 2025"](https://www.exaloop.io/blog/codon-2025). The README claims "Typical speedups over vanilla Python are on the order of 10-100x", "native multithreading … (no GIL!), GPU" and "Full interoperability with Python's ecosystem" — [Codon README](https://raw.githubusercontent.com/exaloop/codon/develop/README.md). `codon-jit` 0.5.8 was uploaded on 2026-11-23 — [PyPI codon-jit](https://pypi.org/project/codon-jit/). Note that the PyPI name `codon` is an unrelated 2016 package — [PyPI codon](https://pypi.org/project/codon/)
- Excel:
  - xlwings 0.37.17 (2026-12-09, BSD 3-clause) — [PyPI xlwings](https://pypi.org/project/xlwings/)
  - PyXLL 5.13.3 (2026-11-30, proprietary) — [PyPI pyxll](https://pypi.org/project/pyxll/)
  - XLSX.jl 0.13.5 for file I/O — [registry XLSX](https://raw.githubusercontent.com/JuliaRegistries/General/master/X/XLSX/Versions.toml)
  - ORE ships Excel and LibreOffice launchers — [ORE README](https://raw.githubusercontent.com/OpenSourceRisk/Engine/master/README.md)
- Mojo (comparison point): PyPI `mojo` 1.2.0 was uploaded on 2026-10-22 under "LicenseRef-MAX-Platform-Software-License", which is not OSI open source — [PyPI mojo](https://pypi.org/project/mojo/)

### Inferences
- What each engine must expose to a Python dashboard:
  - C/C++: an extension module (nanobind/pybind11) or a C ABI shared library (ctypes/cffi), returning Arrow buffers. Ships as one wheel with no extra runtime.
  - Rust: a PyO3/maturin wheel. This is the smoothest packaging story (abi3 wheels, cross-compilation).
  - Julia: juliacall embeds libjulia in the Python process. It pays Julia startup and JIT latency (reduced with PackageCompiler sysimages or Julia 1.12 `juliac`; background knowledge) and needs a managed Julia depot at deploy time.
  - .NET: pythonnet loads the CLR or CoreCLR in-process. Alternatively, a separate ASP.NET service (HTTP/gRPC/Arrow Flight) gives looser coupling.
  - Codon: compile to a Python extension or shared library, or use `@codon.jit` from CPython. Interop back to CPython objects goes through the CPython runtime.
- Out-of-process services (HTTP, or Arrow Flight with Arrow IPC streams) suit every candidate and isolate crashes, which matters for C/C++. The cost is serialisation, which Arrow IPC largely avoids, plus another deployable component.
- Excel for every candidate is most practical through Python (xlwings/PyXLL) calling the engine. .NET is the exception: Excel-DNA gives native C# UDFs and is the strongest direct Excel story (background knowledge; the NuGet query for Excel-DNA failed on a BOM parsing error, so its version was not verified). C++ can build XLLs through the Excel C API.

### Gaps
- The versions and performance of Blazor/.NET 10 and Excel-DNA were not verified.
- Codon GPU support is described only in its README; no independent verification.
- No measured benchmarks of juliacall or pythonnet call overhead were collected.

## B1. Published benchmarks of LLM coding performance by language

### Takeaway
Per-language evidence consistently shows a resource-driven hierarchy. Python, Java and JS/TS score best. C++, C# and Rust are close behind on function-level tasks. Julia trails Python by about 21 percentage points on average (MultiPL-E, 2025 study of six LLMs). On repository-level agentic tasks (SWE-bench Multilingual), Rust had the highest resolution rate and C/C++ the lowest in the original release. Frontier 2026 model cards report only aggregate SWE-bench Multilingual scores, with no per-language split found. No published benchmark covers Codon, and I found none reporting per-language agentic results for Julia.

### Cited Findings
- Aider polyglot benchmark: 225 of the "most difficult" Exercism exercises (out of 697) in C++, Go, Java, JavaScript, Python and Rust — [Aider polyglot announcement](https://raw.githubusercontent.com/Aider-AI/aider/main/aider/website/_posts/2024-12-21-polyglot.md). The leaderboard data file has 69 entries. The latest date is 2025-10-03 (DeepSeek-V3.2-Exp Reasoner, 74.2%), and the top score is gpt-5 (high) at 88.0% (2025-08-23), followed by gpt-5 (medium) 86.7% and o3-pro (high) 84.9%. The data has no per-language fields — [Aider polyglot_leaderboard.yml](https://raw.githubusercontent.com/Aider-AI/aider/main/aider/website/_data/polyglot_leaderboard.yml). Interpretation: the leaderboard is saturated and has not been updated for 2026 models. It contains no Julia, C# or C.
- SWE-bench Multilingual has "9 programming languages, 42 repositories, 300 instances" — [SWE-bench datasets guide](https://raw.githubusercontent.com/SWE-bench/SWE-bench/main/docs/guides/datasets.md). The Mercor leaderboard describes 298 issues in 42 repositories (minor discrepancy) — [Mercor SWE-bench Multilingual leaderboard](https://www.mercor.com/apex/oss-benchmarks/oss-swe-bench-multilingual-leaderboard/). The official page (via search extract) says "Resolution rate varies by language … with Rust having the highest resolution rate and C/C++ the lowest" for its reference agent at 43% overall — [swebench.com Multilingual](https://www.swebench.com/multilingual.html)
- The 2026 aggregate self-reported SWE-bench Multilingual scores include Grok 4.5 (high) 78.0%, Kimi K2.6 (thinking) 76.7% and DeepSeek-V4-Pro (max) 76.2%. No per-language split is given — [Benchmark Registry SWE-bench Multilingual](https://benchmarkregistry.org/benchmarks/swe-bench/multilingual)
- Multi-SWE-bench (ByteDance, NeurIPS 2025 D&B) covers Java, TS, JS, Go, Rust, C and C++. It reports that "high-level general-purpose languages outperform systems programming and low-level/high-performance computing languages", using older models (GPT-4o, o1, Claude 3.5/3.7) — [Multi-SWE-bench arXiv 2504.02605](https://arxiv.org/abs/2504.02605); [NeurIPS paper](https://proceedings.neurips.cc/paper_files/paper/2025/file/5afa9cb1e917b898ad418216dc726fbd-Paper-Datasets_and_Benchmarks_Track.pdf)
- MultiPL-E low-resource study ("No Silver Bullet", Jan 2025; six LLMs, pass@1 averaged over 50 runs): the average gap between Java/Python and Julia is 10.9/20.8 points. Julia pass@1 ranges from 19.2% to 61.4%, against 30.6% to 74.9% for Java/Python. Fine-tuning and in-context techniques gave inconsistent gains ("no silver bullet") — [arXiv 2501.19085](https://arxiv.org/abs/2501.19085) (via search extract)
- The original MultiPL-E found statistically reliable pass@1 differences between every language and Python, Julia included (Codex-era models) — [arXiv 2208.08227](https://arxiv.org/abs/2208.08227). MultiPL-T fine-tuning gave Julia a 67% relative gain for a 15B model — [arXiv 2308.09895](https://arxiv.org/abs/2308.09895)
- McEval (ICLR 2025): 40 languages and about 16K samples covering generation, completion and explanation, including C#, Julia and Rust. The authors report gaps between open and closed models across many languages and weak low-resource-language results for unaligned models — [arXiv 2406.07436](https://arxiv.org/abs/2406.07436); [McEval site](https://mceval.github.io)
- Longtail-SWE (Nov 2026) targets "SWE tasks for underrepresented languages". Only the title was retrieved — [arXiv 2611.10304](https://arxiv.org/pdf/2611.10304)
- HPC kernels (Godoy et al., ORNL): Copilot/Codex generating AXPY, GEMV, GEMM, SpMV, Jacobi and CG kernels across C++ (OpenMP, Kokkos, CUDA, HIP…), Fortran, Python and Julia. "OpenMP, CUDA score really high, while HIP is still lacking", and Julia prompts did well for its mature packages — [arXiv 2306.15121](https://arxiv.org/abs/2306.15121); [ORNL](https://www.ornl.gov/publication/evaluation-openai-codex-hpc-parallel-programming-models-kernel-generation). A Llama-2 follow-up evaluated 144 kernels across C++, Fortran, Python and Julia — [OSTI 2474767](https://www.osti.gov/biblio/2474767)

### Inferences
- Rough ordering of expected AI-agent proficiency for this platform: Python ≈ C++ ≈ C# ≈ Rust (high-resource; on agentic tasks Rust may beat C/C++ thanks to compiler feedback and Cargo's uniform tooling) > Julia (mid/low-resource, about a 10–20 point function-level gap in 2025 studies; likely smaller with 2026 frontier models, but unmeasured) > Codon and Mojo (no benchmarks; syntax close to Python helps, but semantic differences such as static typing and missing CPython features are not represented in training data).
- The benchmark gaps came from 2024–2025 models. Frontier 2026 models are near ceiling on function-level suites, so the practical differences show up mainly at repository and agentic level, where per-language 2026 data is not published.

### Gaps
- Exact per-language SWE-bench Multilingual percentages (the official figure 2) could not be retrieved because swebench.com was blocked.
- I found no 2025–2026 frontier-vendor model card with a per-language breakdown (C, C++, Rust, C#, Julia).
- I found no HumanEval-X, CRUXEval-X or Julia-specific/CUDA-specific benchmark numbers in this session.
- No benchmark covering Codon was found.

## B2. Agent effectiveness factors (typing and compiler feedback, memory safety, API drift, HPC/GPU)

### Takeaway
Compiler and test feedback loops are the single largest lever. In Rust studies they matter more than model choice, and they narrow the gaps between models. Rust's strictness makes first attempts harder but catches errors. One study found agents escape the borrow checker by using `unsafe`, which needs policy guards. LLM-written C/C++ shows substantial memory-safety defects in formal-verification studies, though one 2026 study finds it no worse than human C. Deprecated or evolving APIs are a measured failure mode even in Python, and providing documentation does not fully fix it. That matters most for fast-moving ecosystems such as Julia packages, Mojo and Codon.

### Cited Findings
- C-to-Rust translation (arXiv 2512.02567): model choice causes up to 9 points of difference, "but feedback loops have an even bigger effect … the first feedback loop has a high impact", and with feedback "the differences across models diminish" — [arXiv 2512.02567](https://arxiv.org/abs/2512.02567)
- Generative Compilation (arXiv 2607.13921; seven models, repository-level Rust): on-the-fly compiler feedback cut non-compiling outputs from 20.7% (post-generation feedback) to 13.1% and improved functional correctness. The authors write that Rust's rich static semantics give stronger guarantees, but its strictness makes generation harder — [arXiv 2607.13921](https://arxiv.org/abs/2607.13921); [ICML 2026 listing](https://icml.cc/virtual/2026/82791)
- AdaTrans (arXiv 2606.31706): when the borrow checker rejects code, models "frequently resort to unsafe blocks or raw pointers to suppress compiler errors" — [arXiv 2606.31706](https://arxiv.org/pdf/2606.31706)
- FormAI (Tihanyi et al.): at least 51.24%, later revised to at least 62.07%, of GPT-generated C programs were vulnerable under bounded model checking, with buffer overflows prominent — [arXiv 2404.18353](https://arxiv.org/abs/2404.18353). WildCode: 14.85% of C/C++ programs had at least one violation counting only six risky functions, described as an undercount — [arXiv 2512.04259](https://arxiv.org/pdf/2512.04259). A 2026 human-vs-LLM comparison found human C had the most issues (CWE-120 was 50.2% of human issues) and LLMs produced fewer high-severity memory-safety findings, but "the memory-safety reduction does not translate into safer C code overall" — [arXiv 2609.12708](https://arxiv.org/pdf/2609.12708). Also [LLM-CSEC arXiv 2511.18966](https://arxiv.org/html/2511.18966v1). (All via search extracts.)
- Deprecated APIs: seven LLMs tested on 145 deprecated-to-replacement mappings in eight Python libraries often produced deprecated calls, attributed to training data and the lack of deprecation knowledge at inference — [arXiv 2406.09834](https://arxiv.org/abs/2406.09834). An April 2026 study of 270 real API updates found that retrieved documentation can conflict with the model's internal knowledge and correct documentation "does not guarantee the model follows it". The version-conditioned benchmark GitChameleon 2.0 reports 48–51% success — [arXiv 2604.09515](https://arxiv.org/abs/2604.09515)
- Package hallucination: one-character misspellings in library names triggered hallucinations in up to 26% of tasks — [arXiv 2509.22202](https://arxiv.org/pdf/2509.22202v1)
- HPC: in Godoy et al., OpenMP and CUDA kernel generation scored high and HIP lagged — [arXiv 2306.15121](https://arxiv.org/abs/2306.15121)

### Inferences
- For an AI-written engine, these properties matter most, in order:
  1. A fast, deterministic compile/test/feedback loop with precise diagnostics (Rust, C#, and C++ with sanitizers).
  2. Memory safety by default, or automated detection (Rust and C# by construction; C/C++ only with ASan/UBSan/Valgrind in CI).
  3. Training-data volume and API stability (C++, C#, Python, Rust high; Julia moderate, with fast package churn such as Enzyme.jl 0.13.x at patch 221; Codon and Mojo low).
  4. Uniform tooling and lockfiles (Cargo, dotnet/NuGet, Julia Pkg Manifest.toml, uv for Python; C++ fragmented across CMake, Conan and vcpkg).
- Using QuantLib from any language exposes agents to its five-release deprecation cycle, so pinning versions and giving the agent the changelog in context is advisable.
- Julia's dynamic typing and multiple dispatch move many errors to run time (method errors, type instability that shows up only as slowness). Agents therefore depend more on tests and on tools such as JET.jl (background knowledge) than they do in Rust or C#.

### Gaps
- I found no controlled study comparing static and dynamic typing for agent success that holds training-data volume constant.
- I found no study measuring deprecated-API hallucination specifically in Julia, Mojo or Codon; that evidence is anecdotal only.
- I found no 2025–2026 study comparing LLM-generated Julia and C++ HPC code correctness with frontier models (the Godoy et al. results are from the Codex and Llama-2 era).

## B3. Tooling support for agents per language, and the practical implication

### Takeaway
Agent-facing tooling is maturing unevenly. Modular publishes official agent skills and a docs MCP server for Mojo. Julia has several community MCP servers that give agents a persistent REPL, which matters because of JIT latency. Rust, C#, C++ and Python rely on standard language servers, formatters, linters and lockfile package managers that general coding agents already use well. For a platform where a generator emits model code and agents write the runtime, the deciding properties are: strict compile-time checking, fast iteration, a reproducible build with lockfiles, large training corpora, stable APIs, and cheap Python interop.

### Cited Findings
- Modular publishes official agent skills (Agent Skills standard; `npx skills add modular/skills`) covering Mojo syntax, patterns and workflows, plus a Mojo docs MCP server indexing stable and nightly docs. It acknowledges a lag between language changes and skill updates, and positions the skills as a way to update older Mojo projects for 1.0 — [Modular AI skills docs](https://docs.modular.com/mojo/tools/skills); [Modular coding assistants](https://docs.modular.com/coding-assistants/); [Modular forum: AI Skills Repo preview](https://forum.modular.com/t/introducing-the-modular-ai-skills-repo-private-preview/2800). A Modular site banner read "Qualcomm to Acquire Modular" (seen only as a banner title; details not verified) — [Modular blog](https://www.modular.com/blog/how-i-built-a-pure-mojo-app-and-10-libraries-with-ai-agents)
- Julia (all community projects): julia-mcp keeps Julia sessions alive across agent calls — [Julia Discourse: julia-mcp](https://discourse.julialang.org/t/ann-julia-mcp-persistent-julia-sessions-for-ai-assistants/135386). Kaimon.jl is an MCP server giving agents execution, debugging, profiling and testing — [Julia Discourse: Kaimon.jl](https://discourse.julialang.org/t/ann-kaimon-jl-opening-the-gate-between-ai-agents-and-julia/135880). MCPRepl.jl shares a REPL with the agent — [Julia Discourse: MCPRepl.jl](https://discourse.julialang.org/t/ann-mcprepl-jl-share-your-repl-with-your-ai-agent/130536). There is also a community thread on "Best Practices for Using Coding Agents with Julia" — [Julia Discourse](https://discourse.julialang.org/t/best-practices-for-using-coding-agents-with-julia/136829)
- Rust: autodiff and CI tooling is integrated into rustup (`rustup +nightly component add enzyme`) — [rustc-dev-guide](https://rustc-dev-guide.rust-lang.org/autodiff/installation.html). Python and Rust share packaging through maturin 1.16.0 — [PyPI maturin](https://pypi.org/project/maturin/)

### Inferences
- Agent-tooling score (high to low):
  - **Rust** (cargo build/test/clippy/fmt, rust-analyzer, Cargo.lock, Miri; strict compiler as oracle) ≈ **C#/.NET** (dotnet CLI, Roslyn analyzers, NuGet lock files, nullable reference types).
  - Then **Python control plane** (uv lockfiles, ruff, pyright/mypy, pytest).
  - Then **C++** (clangd, clang-tidy, sanitizers, but fragmented builds and package managers, and undefined behaviour not caught by the compiler).
  - Then **Julia** (LanguageServer.jl, JET.jl, Manifest.toml and Pkg are good, but runtime-only type errors and JIT latency slow the agent loop; community MCP servers mitigate this).
  - Then **Codon** (small user base, partial CPython compatibility, sparse docs, no agent guidance found).
  
  This ordering is background knowledge on standard tools combined with the cited evidence on compiler feedback; it was not directly measured.
- Implication for this platform: generated model code needs a target whose compiler rejects most generator mistakes and whose error messages an agent can act on. Rust and C# score best. C++ is acceptable with mandatory sanitizers and tests, and Julia only with strong test, JET and type-stability checks. Library reach (QuantLib, solvers, AD) can be borrowed through Python or C ABIs, so the binding layer quality (PyO3, nanobind, pythonnet, juliacall) matters as much as native libraries.

### Gaps
- I did not verify official MCP servers or agent guidance from the Rust project, Microsoft/.NET, the Julia language team or Exaloop/Codon in this session. Searches surfaced only Modular (official) and Julia (community).
- No quantitative study of agent productivity per language with tooling held constant was found.
