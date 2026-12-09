# Needs, objective and use cases that drive the platform and architecture choices

Written 2026-12-09 from the owner's directions during Milestones I and II. It is deliberately
not tied to modelx: the platform itself is open to reconsideration. Points marked (assumed) are
inferred, not stated by the owner, and need confirmation.

## Objective

Be able to assemble new financial models quickly, with Claude doing most of the assembly, and
to put interactive dashboards on top of them that guide investment strategy for an insurance
balance sheet. A model is a means: the product is the answer to "what happens to capital,
solvency and earnings if we invest this way", obtained fast enough to explore alternatives
interactively.

## What the models compute

- **Asset–liability projections**: assets, liabilities, cash, FX, collateral and derivatives
  month by month over long horizons (50 years), with management actions (rebalancing,
  reinvestment, funding of shortfalls) at set dates.
- **Liabilities** of long-term insurance business, policy by policy (fixed deferred annuities
  today), including sensitivities to rates and spreads.
- **Assets** instrument by instrument: bonds, floating and structured instruments (ABS as the
  irregular example), derivatives with collateral, new issues and seasoned instruments in a
  reinvestment universe.
- **Portfolio decisions**: from fixed-proportion rules to rule-based strategies to optimisation
  (linear, quadratic, integer), with the optimisation problem written in an intuitive algebraic
  syntax.
- **Regulatory balance sheets**: best-estimate liabilities by a scenario-based approach
  (finding the asset amount that funds the liabilities), risk margin and capital requirement.
  The Bermuda economic balance sheet is the worked example, not the only target; other regimes
  must fit the same building blocks.

## Representative models for any platform comparison (owner, 2026-12-09)

Platform selection must be analysed on the complex SEC models, not on toys: the `*_US_SEC`
product models under `lifelib/libraries/uslib/products/` (variable annuity, fixed indexed
annuity, registered index-linked annuity, indexed and variable universal life, guaranteed
universal life, universal life, whole life, term life, immediate, deferred income and fixed
deferred annuities), each with its own model point table, specification, sample and tests,
and `dv01_sec` built on one of them. They carry what real liability models contain: hundreds
of interdependent variables, policy-level heterogeneity, data-dependent branches, account
mechanics, guarantees and riders, lags, and nested or scenario-dependent calculations.

Also part of the representative set (owner, 2026-12-09):
- **The UK models** under `lifelib/libraries/uklib/products/` (with-profits, unit-linked bond,
  pension annuity, whole of life, term assurance, critical illness, income protection). The SEC forms
  (`*_UK_SEC`, one per product, with tests `test_*_uk_sec.py`) are in upstream lifelib 0.17.6
  (the release on the package index); this fork holds only the scalar forms (`*_UK_S`). A
  comparison uses the 0.17.6 release, unpacked outside the repository.
- **The DV01 model** (`uslib/products/fixed_deferred_annuity/dv01_sec`): a nested model, with
  valuations at several dates under shocked curves on top of a policy projection, a market
  Space, items per policy, date, scenario and shock, and collection of results across items.
- **The Bermuda EBS models** (`devnotes/alm/core/frameworks/bermuda/` on the `almcore`
  libraries, and the Milestone II asset model `devnotes/alm/m2/`): asset–liability projection
  with a book that grows and merges, collateral and FX, decisions and funding inside the time
  loop, a best-estimate solve over funding trials, and stresses.

## Workloads that define performance

Speed matters as throughput of many valuations, end to end, not as one run:

1. **Capital at one date**: the best estimate under the base scenario and under every capital
   stress.
2. **Forward balance sheet**: best estimate and capital at future dates inside a projection,
   each starting from the projected state at that date.
3. **Outer scenarios**: many such projections over stochastic scenarios.
4. **Strategy exploration**: the same batches repeated for alternative investment strategies,
   ideally at interactive speed behind a dashboard.

These nest, so the count of underlying projections is large (scenarios × dates × stresses ×
solve trials × 600 months × thousands of instruments and policies). The architecture must
share what does not depend on the scenario, pay per valuation only for what does, use all
cores, and keep memory bounded. Savings specific to a test set-up do not count.

## Requirements on the platform

- **Fast**: native execution of the whole calculation, with no interpreter in the inner
  loops; compiled kernels wherever they are clearly faster; parallel across scenarios.
- **Transparent**: every reported number can be traced to the formula and inputs that
  produced it; calculations stay granular (per instrument, per policy); aggregation only
  limits what is exported, and detail is available on request.
- **Declarative, recursive model definition** (owner, 2026-12-09): complex projection models
  such as liabilities are much easier to maintain when each variable is defined by its
  relationship to other variables (for example `x(t)` in terms of `x(t-1)` and `y(t)`), with
  the order of calculation worked out by the platform. Sequential code, which can only be
  understood and changed as a whole, is what to avoid. The owner is not sure whether another
  form gives the same maintainability; any alternative must show that a single relationship
  can be read, changed and tested on its own.
- **Recursion only where it earns its keep** (owner, 2026-12-09): not every calculation
  should be recursive. Straightforward, self-contained calculations such as bond or derivative
  pricing have no need of it and must not pay its performance price; they belong in direct
  code (kernels). The recursive form is for models whose difficulty is the web of
  relationships between variables over time (liability projections, balance-sheet roll-forward,
  management rules). The platform must let the two coexist, with recursive definitions
  calling direct code cheaply.
- **Composable**: models are assembled from library building blocks by ordinary means of the
  platform, not through a bespoke construction layer; a new instrument type, liability
  product, strategy or regulatory regime is added without editing the core.
- **Assemblable by Claude**: the building blocks, their interfaces and their conventions must
  be regular and explicit enough that an AI assistant can assemble, modify and check a model
  reliably, and that a person can review what was assembled. Short edit–build–run cycles
  (seconds, not minutes) (assumed).
- **Usable interactively**: results that a dashboard can query, with fast re-runs when a
  strategy parameter changes, and partial recomputation where possible (assumed).
- **Correct and reproducible**: results reproducible across runs, machines and platforms under
  a defined numerical contract; each block testable against an independent reference.
- **Deployable**: works with a C compiler, with prebuilt binaries where no compiler is
  available, and with free-threaded Python; modest hardware (a few cores) should already be
  useful, with scaling to more.
- **Selection criteria named by the owner for the calculation platform** (2026-12-09), each to
  be assessed for every candidate:
  - *Integration with the dashboard*: how the engine is called from and feeds an interactive
    front end (in-process or as a service, latency of a re-run on a parameter change, partial
    recomputation, streaming of results, querying of detail on request).
  - *Deployability*: installing and running on a user's machine and on a server or cloud
    without a toolchain; packaging; operating-system coverage; operational complexity.
  - *Reproducing a past run* (clarified by the owner, 2026-12-09): results of an older version
    of a model can be reproduced later, to within a tolerance, possibly in a different
    environment set-up (for a Python platform, by installing the older packages). Exact bits
    are not the requirement. This is a qualitative assessment of each platform's portability
    over time (can old versions of the language, packages and model still be installed and
    run), not something to measure in a pilot.
- **Open to change underneath**: the modelling framework, its compiler and its memory
  management may be modified or replaced if that serves the objective.

## What is open

- **The platform itself.** The work so far uses modelx (formulas as cached cells in spaces),
  compiled with modelx-cython, calling Cython kernels. Measured so far: a compiled model can
  run with no interpreter calls per month; kernels holding per-instrument state run about 17x
  faster than the same logic as cells per instrument; the compiled route has costs (long
  builds, fixed sizes set at build time, no cache invalidation, state hidden inside kernels).
  Whether this remains the right base, against alternatives such as array or dataframe engines,
  a purpose-built projection engine with a thin modelling layer, JIT-compiled Python, or a
  compiled language with Python bindings, is to be reconsidered against the needs above.
- **Where transparency is delivered**: in the calculation engine itself, or by a separate
  explain-on-request path over a fast engine.
- **The dashboard layer** and how it talks to the engine (precomputed batches, on-demand
  recomputation, proxies fitted to nested results) (assumed scope).
- **Scenario and market input**: one market source for assets and liabilities; how scenario
  sets enter.
- **Liabilities that react to assets** (for example crediting linked to asset yield), which
  need month-by-month coupling.

## Out of scope for now (assumed)

Production data pipelines, accounting ledgers, regulatory filing formats, and tuning of any
particular investment strategy.
