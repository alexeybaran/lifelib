# Cashflower: dependency analysis and execution order

Research date: 2026-12-11. Version studied: **cashflower 0.10.9** (PyPI sdist, uploaded 2026-10-12).

How this was checked:

- Source read from the PyPI sdist `cashflower-0.10.9.tar.gz`. `graph.py`, `core.py` and `start.py` on the GitHub `main` branch (raw.githubusercontent.com) are byte-identical to the sdist, so line numbers below apply to both.
- Documentation read from https://cashflower.acturtle.com (pages fetched 2026-12-11).
- Release notes read from a third-party mirror of the GitHub release notes (https://data.safetycli.com/packages/pypi/cashflower/changelog), because github.com itself (web pages and API) was not reachable from this session. Dates come from the PyPI JSON API (https://pypi.org/pypi/cashflower/json).
- Older sdists (0.4.0, 0.5.0, 0.6.0, 0.7.0, 0.7.3, 0.8.0, 0.9.1, 0.9.6, 0.10.0, 0.10.6, 0.10.8) were unpacked and diffed to date the engine changes.
- **Nothing was executed.** Every statement about behaviour is from reading the code. Items marked **[inference]** are my reading of what the code would do in a case the docs and tests do not cover. Items marked **[not verified]** could not be checked.

Short summary of the mechanism: Cashflower parses each variable's source with `ast`, builds an unlabelled "who calls whom" graph in networkx, peels it level by level (Kahn style), and treats a strongly connected group as one unit that is stepped through time one `t` at a time. The time offset in a call is checked for form but only its **sign** is used, to choose a forward or backward loop. Every variable keeps a full array over all `t`. There is no generated code: user functions are called as ordinary Python, once per `t` per model point.

---

## 1. What the user writes

A model is four files created by `create_model()`: `input.py`, `model.py`, `run.py`, `settings.py` (`start.py: create_model`, lines 35-49; template in `cashflower/model_tpl/`).

**Variables** are plain functions decorated with `@variable()`. The variable type is decided by the function signature (`core.py: variable`, lines 105-145, and `check_arguments`, lines 31-75):

| Type | Definition | Class |
|---|---|---|
| Regular | `@variable()` on `def f(t)` | `Variable` |
| Constant | `@variable()` on `def f()` | `ConstantVariable` |
| Array | `@variable(array=True)` on `def f()` returning T+1 values | `ArrayVariable` |
| Stochastic | `@variable()` on `def f(t, stoch)` | `StochasticVariable` |

Source: https://cashflower.acturtle.com/variable_types.html

- Parameter names are fixed: one parameter must be called `t`, two must be `t` and `stoch` (`check_arguments`, lines 66-75). A variable cannot be named `t` or `stoch` (`start.py: get_variables`, lines 190-192).
- The decorator must be written with parentheses (`core.py` line 125-126).
- Recursion is written naturally, as in the README:

  ```python
  @variable()
  def survival_probability(t):
      mortality_rate = 0.01
      if t == 0:
          return 1
      return survival_probability(t - 1) * (1 - mortality_rate)
  ```

- Calling a variable with `t` returns one float; calling a regular or array variable with no argument returns its whole NumPy array (`Variable.__call__`, `core.py` lines 184-193). This is how array variables are built from regular ones, for example `return pv_premiums() - pv_claims()` (https://cashflower.acturtle.com/array_variables.html).
- All variables must be numeric (float64) (https://cashflower.acturtle.com/variable_types.html, "Data Type").
- `aggregation_type="sum"` (default) or `"first"` (take the first model point only, for things like interest rate curves) (https://cashflower.acturtle.com/model.html; `core.py` line 498).

**Stochastic variables**: `NUM_STOCHASTIC_SCENARIOS` in settings; `stoch` runs from 1 to N; the output is the average over scenarios (https://cashflower.acturtle.com/stochastic_variables.html; `StochasticVariable`, `core.py` lines 269-309).

**Model point sets**: `ModelPointSet(data=DataFrame, main=True, id_column=None)` in `input.py`. Exactly one set is `main`; the model loops over its rows. Other sets are linked by `id_column` and may have several records per model point, read with `fund.get("fund_value", record_num=1)`. Values are read inside variables with `policy.get("age")` (https://cashflower.acturtle.com/input.html; `core.py: ModelPointSet`, lines 368-403). If no set is defined, a one-row dummy set is used (`start.py` lines 162-166).

**Runplan**: `Runplan(data=DataFrame with a "version" column)`; read with `runplan.get("shock")`; the version is chosen with `python run.py --version 2` (https://cashflower.acturtle.com/input.html; `core.py: Runplan`, lines 312-365).

**Assumptions** are ordinary Python objects in `input.py` (dict, pandas, or the package's `CSVReader`).

**Settings** (`start.py: DEFAULT_SETTINGS`, lines 22-32; https://cashflower.acturtle.com/settings.html): `GROUP_BY`, `MULTIPROCESSING`, `NUM_STOCHASTIC_SCENARIOS`, `OUTPUT_VARIABLES`, `SAVE_DIAGNOSTIC`, `SAVE_LOG`, `SAVE_OUTPUT`, `T_MAX_CALCULATION` (720), `T_MAX_OUTPUT` (720).

**Command line** (`start.py: parse_arguments`, lines 462-479): `--version N`, `--chunk PART TOTAL` (run one slice of the model points), `--graph` (open an interactive dependency graph in the browser, no calculation).

---

## 2. How dependencies are extracted

**Method: static AST parsing of each function's source text. No call tracing.**

`graph.py: get_calls` (lines 12-51):

```python
ast_tree = ast.parse(inspect.getsource(variable.func))
for node in ast.walk(ast_tree):
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name):
            if node.func.id in variable_names:
                raise_error_if_incorrect_argument(node, variable)
                if argument_t_only is False:
                    call_names.add(node.func.id)
                else:
                    if isinstance(node.args[0], ast.Name):
                        call_names.add(node.func.id)
calls = [get_object_by_name(variables, call_name) for call_name in call_names if call_name != variable.name]
```

What this means:

- A dependency is recorded when the source contains a call whose callee is a **bare name** equal to the name of a model variable. `module.var(t)` is not seen; since 0.10.1 the model refuses to start if variables are reachable only through an imported module object and tells the user to use `from module import *` (`start.py: check_input`, lines 211-219; release note 0.10.1).
- **What is recorded: only the pair (caller, callee).** A set of names per variable. The time offset is **not** stored on the edge. Self-calls are dropped from the graph (`if call_name != variable.name`).
- Every branch is included: `ast.walk` visits the whole function, so a call inside `if t == 0:` counts the same as any other.

**Allowed forms of the first argument** are checked at the same time (`graph.py: raise_error_if_incorrect_argument`, lines 205-258). The error message states the rule:

```
The first argument of a model variable can be only:
- t,
- t plus/minus integer (e.g. t+1 or t-12),
- a non-negative integer (e.g. 0 or 12).
```

- So the offset can be any integer literal, not just 1. `t` must be on the left (`arg.left` must be the name `t`), so `1 + t` is rejected, as is `x(s)` with any other name, `x(t * 2)`, `x(max(t-1, 0))`, or `x(t - k)` with `k` a name.
- At most two arguments (time and stochastic scenario).

**The graph** (`graph.py: create_directed_graph`, lines 54-74): a `networkx.DiGraph` whose nodes are the `Variable` objects, with one edge `predecessor -> variable` for each recorded call (callee points to caller).

**The time offset is used in exactly two later places, and only coarsely:**

1. *Same-period edges inside a cycle.* `get_calls(..., argument_t_only=True)` keeps only calls whose first argument is a bare name (that is, `t`). Calls with `t-1`, `t+1` or a constant are left out. This gives the within-period ordering of a cycle (see section 3).
2. *Direction.* `graph.py: analyze_ast_node` (lines 126-144) looks only at the operator:

   ```python
   if isinstance(arg, ast.BinOp):
       if isinstance(arg.left, ast.Name) and arg.left.id == "t":
           if isinstance(arg.op, ast.Add):
               calc_directions.add(-1)
           elif isinstance(arg.op, ast.Sub):
               calc_directions.add(1)
   ```

   `t - k` means forward (+1), `t + k` means backward (-1). The size of `k` is never read.

Consequences for a comparison with a ring-buffer lowering:

- Cashflower never computes a maximum lag, so it has no notion of "how many past periods must be kept".
- **[inference]** Dependencies hidden from the AST are silently missed: a variable called through a helper function that is not itself a variable, through an alias (`f = other_var; f(t)`), or through an attribute. Because result arrays are allocated once with `np.empty` and reused for every model point (`start.py` line 195), a missed dependency would read uninitialised or previous-model-point values instead of raising an error. Not tested here.

---

## 3. Calculation order and cycles

Entry point: `start.py: determine_calculation_order` (lines 307-360). Five steps, numbered in the code comments.

**[1] Build the graph** for all variables.

**[2] Prune to what the output needs.** If `OUTPUT_VARIABLES` is set, keep only those variables and all their ancestors (`graph.py: filter_variables_and_graph`, lines 77-103; breadth-first search over predecessors in `get_predecessors`, lines 181-202). Documented at https://cashflower.acturtle.com/algorithm.html ("Output subset").

**[3] Assign `calc_order` by repeatedly removing source nodes** (Kahn-style layering, not a call to `nx.topological_sort`):

```python
calc_order = 0
while dg.nodes:
    nodes_without_predecessors, has_acyclic_nodes = process_acyclic_nodes(dg)
    if has_acyclic_nodes:                      # [3A] Acyclic
        calc_order += 1
        for node in nodes_without_predecessors:
            node.calc_order = calc_order
        dg.remove_nodes_from(nodes_without_predecessors)
    else:                                      # [3B] Cyclic
        cycles_without_predecessors = find_source_cycles(dg)
        for cycle in cycles_without_predecessors:
            calc_order = process_cycle(cycle, calc_order)
            dg.remove_nodes_from(cycle)
```

- Since **0.10.9**, all nodes removed in the same pass share one `calc_order` (a level). Up to 0.10.8 each node got its own number. (Diff of `start.py` between 0.10.8 and 0.10.9; release note 0.10.9 "Fix variable calculation levels"; tests `test_independent_variables_share_calculation_level` in `tests/test_start.py`.) The documentation page https://cashflower.acturtle.com/algorithm.html still describes the old one-number-per-variable scheme.

**Cycle detection** happens only when no source node is left (`graph.py: find_source_cycles`, lines 299-316):

```python
cycles = list(nx.simple_cycles(dg))
cycles_without_predecessors = [c for c in cycles if len(get_predecessors(c[0], dg)) == len(c)]
if len(cycles_without_predecessors) == 0:
    cycles_without_predecessors = find_source_strongly_connected_components(dg)
```

- First attempt: enumerate all simple cycles and keep those whose ancestor set is exactly the cycle itself (nothing outside feeds it).
- Fallback (added in 0.7.1, release note "added support for handling graphs with strongly connected components"): `nx.strongly_connected_components`, keeping components with no incoming edge from outside (`find_source_strongly_connected_components`, lines 319-345). This covers overlapping cycles such as a<->b and b<->c, where no single simple cycle is closed.
- **[inference]** `nx.simple_cycles` can list a very large number of cycles in a densely connected model; the SCC route alone would be cheaper. No timing of this step is published.

**Processing one cycle** (`graph.py: process_cycle`, lines 374-398):

1. Array variables are refused inside a cycle (`check_for_array_variables_in_cycle`, lines 348-354).
2. A second graph is built over the cycle members only, with **same-period calls only** (`create_directed_graph(cycle, argument_t_only=True)`).
3. `set_cycle_order` (lines 357-371) layers that graph the same way (remove nodes with no predecessors, ties broken by name since 0.10.8) and numbers the members with `cycle_order`. If at some point no member is free of same-period predecessors, the model stops:

   ```
   Circular relationship without time step difference is not allowed.
   ```

4. All members get the same `calc_order` and `cycle = True`.

So a cycle is accepted only if removing the lagged calls leaves an acyclic same-period graph, and that graph's topological order is the order inside each time step. (`cycle_order` was introduced in 0.6.2; the 0.3.4 note says "dealing with cycles within the model components"; in 0.3.3 any cycle was an error and lagged cycles were announced as planned. Source: release notes.)

**[4] Sort** variables by `(calc_order, cycle_order, name)`.

**[5] Direction** (`graph.py: set_calc_direction`, lines 261-281, and `get_calc_direction`, lines 147-178):

- For a non-cycle variable the direction is taken from its **own self-calls** only: `t - k` gives 1 (forward), `t + k` gives -1 (backward), no self-call gives 0 ("irrelevant").
- For a cycle the direction is taken from **all calls among the cycle's members** (including self-calls), and one direction is given to the whole cycle.
- If both signs appear, the model stops: `Bidirectional recursion is not allowed.` (since 0.6.2).
- Calls to variables outside the group do not affect direction; those variables are already complete arrays, so `other(t+1)` and `other(t-1)` are both just array reads.

**How a cycle is calculated** (`core.py: Model.calculate_cycle`, lines 630-648):

```python
if calc_direction in (0, 1):
    for t in range(t_max_calculation + 1):
        for v in variables:
            v.calculate_t(t)
else:
    for t in range(t_max_calculation, -1, -1):
        for v in variables:
            v.calculate_t(t)
```

Time is the outer loop; members are visited in `cycle_order` inside each step; each call writes one cell `self.result[t] = self.func(t)`. Forward is the default when no signed offset is found. The docs describe this as "calculated simultaneously for each t separately" (https://cashflower.acturtle.com/array_variables.html, "Cycle limitations").

**How a non-cycle variable is calculated** (`core.py: Variable.calculate`, lines 199-220): direction 0 builds the array with a list comprehension over all `t`; direction 1 loops `t = 0..T`; direction -1 loops `t = T..0`, each writing `self.result[t] = self.func(t)`.

**No real recursion or memoisation at run time.** A call `av(t-1)` inside a function goes to `Variable.__call__`, which is an array read `self.result[t]` with a range check. The ordering and direction guarantee the cell is already filled. The user's recursive notation is therefore only notation.

**[inference] Gaps in the cycle logic, from reading the code:**

- A call inside a cycle with a constant first argument (`b(0)`) or with a zero offset written as `b(t+0)` is not counted as a same-period edge, so it does not constrain `cycle_order`. If the callee comes later in the order, a stale cell would be read.
- A constant variable (no arguments) called inside a cycle makes `node.args[0]` fail with `IndexError` in `get_calls(..., argument_t_only=True)`, because `c()` has no arguments. It can only arise if the constant variable is itself a member of the cycle.
- Direction uses the sign only, so a cycle member calling `x(t-12)` and another calling `y(t-1)` are both simply "forward"; that is correct for full arrays.

---

## 4. How results are stored

- **Every variable has a full float64 array of length `T_MAX_CALCULATION + 1`** (721 by default), allocated once at start-up and overwritten for each model point (`start.py: get_variables`, line 195: `variable.result = np.empty(settings["T_MAX_CALCULATION"]+1)`).
- Stochastic variables additionally hold `result_stoch` of shape `(NUM_STOCHASTIC_SCENARIOS, T+1)` (line 202) and are averaged over scenarios after the model point is finished (`average_result_stoch`, `core.py` lines 308-309).
- **There is no sliding window or ring buffer.** Nothing analyses which periods are still needed. Working memory per process is (number of variables) x (T+1) x 8 bytes, independent of the number of model points.
- **Variable pruning** is the only reduction of work: with `OUTPUT_VARIABLES` set, variables not needed for the chosen outputs are removed before calculation (section 3, step [2]).
- **Output selection**: per model point, the chosen variables are cut to `T_MAX_OUTPUT + 1` periods and stacked into a `(T_out+1, n_output_vars)` array (`core.py: calculate_model_point`, lines 615-622).
- **Grouping**: results are summed into one array per group, `group_sums = {group: np.zeros((max_output, num_output_variables))}` (line 508). `GROUP_BY=None` gives one total; `GROUP_BY="product_code"` gives one block per value; per-model-point output is obtained with `GROUP_BY="id"` (release note 0.8.0, which removed the separate `AGGREGATE` setting). Variables with `aggregation_type="first"` are added only for the first model point of each group (lines 496-532).
- **Batching**: model points are processed in batches whose per-model-point result arrays are held in a list and then summed (`perform_calculations`, lines 519-535). The batch size is derived from free RAM (`get_batch_size`, lines 539-560; introduced in 0.5.0 "to mitigate MemoryError").
  - **[inference]** The formula is `available_memory // (memory_per_model_point // num_cores)`. Dividing the per-model-point size by the number of cores makes the batch larger, not smaller, under multiprocessing; this looks unintended. In practice a batch will usually cover the whole run, so all per-model-point output arrays are in memory at once before being summed.
  - `allocate_memory_for_output` (lines 457-481) is defined but not called anywhere in 0.10.9.
- Final output is one pandas DataFrame with a `t` column, optional group column, and one column per variable, written to `output/<timestamp>_output.csv` (`start.py: run`, `save_results`).
- A diagnostic file lists, per variable, `calc_order`, `calc_direction`, `cycle`, `cycle_order`, type, aggregation type and accumulated runtime (`core.py: create_diagnostic_data`, lines 650-661).

---

## 5. Execution

- **Outer loop: one model point at a time, in pure Python** (`core.py: perform_calculations` and `calculate_model_point`, lines 581-628). For each model point, levels are visited in `calc_order`; a level is either a cycle (`calculate_cycle`) or a set of independent variables each calculated in full.
- **Per `t`: one Python function call per cell** for regular variables. A model with V regular variables costs about V x 721 Python calls per model point, plus pandas lookups made by the user's code. `ModelPointSet.get` and `Runplan.get` are wrapped in `functools.lru_cache` to soften this (0.4.7, 0.4.11, 0.9.3 release notes).
- **Vectorisation over `t` is opt-in and manual**: the user rewrites a variable as an array variable (`@variable(array=True)`) with NumPy expressions over whole arrays. The docs recommend this only when runtime matters, and array variables cannot be in a cycle (https://cashflower.acturtle.com/array_variables.html). Constant variables are filled with `result.fill(value)`.
- **No vectorisation across model points.** Each model point is a separate pass.
- **Stochastic scenarios**: outside a cycle, the function is called once per scenario per `t` with scalar `stoch` (`StochasticVariable.calculate`, lines 292-306). Inside a cycle, it is called once per `t` with `stoch` as a NumPy array of all scenario numbers (`calculate_t`, lines 286-290). **[inference]** so a stochastic variable in a cycle must be written so that it works with an array-valued `stoch` (no `if stoch == ...`, no `.loc[stoch, ...]` that expects a scalar).
- **Multiprocessing**: `MULTIPROCESSING=True` starts `multiprocessing.Pool(cpu_count)`; each worker re-imports `input.py` and `model.py`, repeats the dependency analysis, calculates one contiguous slice of the main model point set, and the partial DataFrames are added together (`start.py: run_multi_core`, `start_multiprocessing`, `merge_part_outputs`, lines 391-506; https://cashflower.acturtle.com/settings.html). `--chunk PART TOTAL` allows the same split across separate machines or jobs (0.9.4).
- **Compiled parts: only one helper function.** `cashflower/cython/discount.pyx` (47 lines) provides `discount(cash_flows, discount_rates)`, a backward present-value loop over typed `double` arrays with bounds checks off:

  ```cython
  for t in range(n1-2, -1, -1):
      result[t] = cash_flows[t] + result[t+1] * discount_rates[t+1]
  ```

  It is built by `setup.py` with `cythonize` and shipped as `discount.c` plus platform wheels. It first appears in the 0.6.0 sdist (not in 0.5.0's package folder listing I unpacked; the 0.5.5 release note already mentions speeding up `discount()` with `boundscheck(False)`, so it was introduced during 0.5.x). **The calculation engine itself (ordering, loops, variable evaluation) is pure Python in every version examined from 0.4.0 to 0.10.9.** I found no sign of a move of the engine to Cython or C.
- **No Numba, no code generation, no GPU.** Dependencies are pandas, numpy, networkx, psutil (`pyproject.toml`). No search hit and nothing in the source refers to GPU, CuPy, JAX or Numba.

---

## 6. What is rejected, and performance

**Rejected with `CashflowModelError`:**

| Case | Where |
|---|---|
| First argument of a variable call is not `t`, `t +/- integer literal`, or an integer literal | `graph.py: raise_error_if_incorrect_argument` |
| More than two arguments in a variable call | same |
| Same-period cycle ("Circular relationship without time step difference") | `graph.py: set_cycle_order` |
| Both `t-k` and `t+k` within one variable's self-calls or within one cycle ("Bidirectional recursion is not allowed") | `graph.py: get_calc_direction` |
| Array variable inside a cycle | `graph.py: check_for_array_variables_in_cycle` |
| Reading a period outside `0..T_MAX_CALCULATION` at run time (user must guard `t == 0` or `t == T_MAX`) | `core.py: Variable.__call__` lines 188-191 |
| Regular variable returning more than one value per period | `core.py: check_single_value` (added 0.10.8) |
| Parameter names other than `t` / `stoch`; variable named `t` or `stoch` | `core.py: check_arguments`; `start.py: get_variables` |
| Stochastic variable without `NUM_STOCHASTIC_SCENARIOS` | `start.py` lines 196-200 |
| Variables used through `import module` instead of `from module import ...` | `start.py: check_input` |
| Non-numeric results | conversion to float64 fails; docs "Data Type" |

**Not supported by design (from the code and docs):**

- Any index other than time and scenario. There is no second user index such as duration, fund, or age; multiple records per model point are handled by hand with `record_num`.
- Data-dependent or computed time arguments (`x(t - lag)` with `lag` a variable, `x(s)` in a loop over `s`). The stated alternative is to take the whole array with `x()` and index or slice it.
- Dynamic control over the projection length per model point: every model point runs all `T_MAX_CALCULATION + 1` periods.
- **[inference]** Dependencies reached through helper functions or aliases are not detected (section 2).

**Performance:**

- **No published timings or benchmarks were found** in the documentation, the README, the release notes, or by web search. **[not verified]** whether any exist in GitHub issues or discussions, which I could not open.
- The only timing in the docs is an example log in https://cashflower.acturtle.com/settings.html showing 1,534 model points taking 64 seconds between "Starting calculations" (14:40:08) and "Preparing output" (14:41:12), with the model, variable count and hardware unstated. It is an illustration, not a benchmark; it corresponds to roughly 42 ms per model point.
- Qualitative statements by the authors: array variables "significantly enhance runtime performance compared to regular ones"; `discount()` "significantly improves the calculation time"; multiprocessing gives "the more cores, the faster calculation".
- Expected cost structure from the code: time is linear in model points x variables x periods, dominated by Python call overhead and by whatever pandas lookups the user's functions perform; ordering is done once per process.

---

## 7. Maturity

- **Version**: 0.10.9, released 2026-10-12 (PyPI). Still 0.x; 0.8.0 and 0.10.0 were declared not backward compatible in their release notes.
- **Release history**: 60 releases on PyPI since 0.2.6 (2022-11-04). Recent cadence: 0.10.6 on 2025-07-27, then a gap of about a year to 0.10.7 (2026-07-23), 0.10.8 (2026-07-24), 0.10.9 (2026-10-12).
- **Recent changelog** (mirror of GitHub release notes):
  - 0.10.9: "Fix variable calculation levels" (pull request 547, first outside contributor named in the notes).
  - 0.10.8: deterministic column order for cyclic variables.
  - 0.10.7: "The update to the `discount` function" (the 0.10.6 to 0.10.8 diff shows a new docstring for `discount` and the new single-value check for regular variables; I did not unpack 0.10.7 separately).
  - 0.10.5: `--graph` view and refactoring. 0.10.1: models split across modules. 0.10.0: `run()` returns `(output, diagnostic, log)`.
  - 0.9.x: CLI chunking, custom CLI arguments, optional model point sets.
  - 0.8.0: `GROUP_BY` replaces `AGGREGATE` and `GROUP_BY_COLUMN`.
  - 0.7.1: SCC handling. 0.7.0: stochastic variables. 0.6.2: `cycle_order`, bidirectional recursion banned. 0.5.1: array variables. 0.5.0: batching. 0.4.0: `@variable` decorator and networkx. 0.3.4: NumPy storage and first cycle support.
- **Licence**: MIT (`LICENSE` in the sdist, "Copyright (c) 2022"; stated at https://cashflower.acturtle.com). The PyPI metadata has no licence field or classifiers.
- **Maintainers**: author field is Zuzanna Chmielewska (`pyproject.toml`); GitHub organisation `acturtle`. Release notes show nearly all changes by the same person. **[not verified]** star count, number of contributors, open issues (GitHub not reachable).
- **Requirements**: Python >= 3.11; dependencies pinned exactly (`pandas==2.2.2`, `numpy==2.0.1`, `networkx==3.1`, `psutil==5.9.5`), which can conflict with other packages in the same environment. The 0.10.9 wheels on PyPI are CPython 3.11 only (macOS arm64, manylinux and musllinux x86_64, Windows 32 and 64 bit); other Python versions build the Cython extension from the sdist.
- **Tests and docs**: five unit test files in the sdist (`tests/test_core.py`, `test_graph.py`, `test_start.py`, `test_discount.py`, `test_utils.py`), plus a `dev_models` regression folder in the repository that is not in the sdist (https://cashflower.acturtle.com/testing.html). CI runs pytest on Python 3.11 only (`.github/workflows/pytest.yml`). Documentation is a Sphinx site with user and developer guides; the algorithm page lags the 0.10.9 code slightly (section 3).

---

## Comparison points for the loop-lowering converter

| Aspect | Cashflower 0.10.9 | Converter (as described in the request) |
|---|---|---|
| Dependency source | AST of each function; bare-name calls only | Recursive memoised formulas in Python |
| Offset information kept | Sign only (`t-k` forward, `t+k` backward); form validated | Needed in full to size ring buffers |
| Ordering | Kahn layering; SCC or simple cycle as one unit; same-period sub-order inside the unit | Per-policy month loop |
| Cycle rule | Lagged cycle allowed; same-period cycle and mixed direction rejected | (to compare) |
| Storage | Full `T+1` array for every variable | Small ring buffers |
| Evaluation | Interpreted Python call per cell; optional hand-written NumPy array variables | Generated CPU loops and GPU kernels |
| Parallelism | Processes over slices of model points | (to compare) |

Two ideas in Cashflower that map directly onto a lowering pass:

1. Splitting a cycle's edges into "same period" and "lagged", and requiring the same-period part to be acyclic, is exactly the condition for a group of variables to be computable inside one iteration of a time loop.
2. Choosing one direction per strongly connected group from the sign of the offsets, and rejecting mixed signs, is the condition for a single-pass loop.

What Cashflower does not do, and a lowering pass must: record the offset magnitude per edge, merge independent variables with the same direction into one loop, and decide how many past periods each variable must retain.

---

## Files examined

Scratch copies (downloaded, not executed) are under
`/tmp/claude-0/-home-user/687cf214-ce05-5b50-a39b-63c0d5b33c69/scratchpad/loopres/cashflower/`:

- `sdist/cashflower-0.10.9/cashflower/graph.py` (398 lines), `core.py` (661), `start.py` (646), `cython/discount.pyx` (47), `utils.py`, `reader.py`, `visualize.py`, `model_tpl/`, `tests/`
- `old/<version>/` for the eleven older sdists
- `docs/*.html` (documentation pages), `web/safety*.html` (release-note mirror), `pypi.json`
