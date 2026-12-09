# Independent critique of PLAN-M2.md version 10

Independent reviewer, 2026-12-09, read-only; nothing rebuilt or re-timed. Paths under `devnotes/alm/`;
"RECORD" is `experiments/m2/<x>/RECORD.md`.

## Blockers

**B1. The proof standard is an architecture choice that is not in the register, and it settles row 2 in advance.**
Every proof is "bit-equal to the M2 step / Milestone I" (sections 4 and 7). To meet it, the kernel carries three
things:
- an emulation of CPython 3.13's set iteration order (`m2/native/nkern/kbook.pyx:21-23, 297`);
- NumPy's bundled OpenBLAS `ddot`, found by globbing `numpy.libs/libscipy_openblas*.so` (`kbook.pyx:61-74`). This
  is the Linux pip-wheel layout only;
- a `MarketContext` vtable slot, used by position (`kbook.pyx:77-84`).

N1 states that form C "cannot reproduce that order without becoming form K" (n1 RECORD:51-54). The rule therefore
rejects form C before any timing is taken. It also conflicts with direction 4 (prebuilt binaries) and with Windows
and macOS. Whether OpenBLAS's choice of kernel by CPU keeps the bits the same on another machine is not
established.

*Change:* add a row "numerical contract", with two options:
- (a) reproduce Milestone I's order;
- (b) a library-defined deterministic order with no BLAS. Results are bit-equal across runtimes and platforms
  within the library, and checked against Milestone I by tolerance plus the accounting identities.

Make it an owner decision (D8) and add a risk line. Until it is decided, state W1's and W6's proofs under both
options.

**B2. Row 2 (form K or form C) cannot be closed fairly by W6 and D3 as designed.**
- *Part times are not timings.* A part's ms is its Ir share times median wall (n1 RECORD:74). At 5,000, decision
  and funding is 61.6 M Ir in both first run and repeat, shown as 10.0 and 17.0 ms (`parts.json`; section 6 part
  1). D3's band (5-process wall spread) cannot apply to such parts.
- *W6 measures one part and infers three.*
- *The parts cannot be chosen separately.* Book update, decision and funding share the units state. Only the
  per-unit quantities (valuation, receipts per unit) can be split off. "Form K or C, part by part" is not a real
  set of options.
- *W6 keeps form C's built-in overwork.* Form C's index evaluates `units` for 3.27 M slots against 0.94 M held
  instrument-months, and form C is built once per book size (n1 RECORD:36-38, 71-72). Neither the layout nor the
  cost to prebuilt binaries is in the evidence.
- *Live runs are left out (direction 1).* Form C live at 100: 20.4 s / 21.3 s and 3.9 GB; form K: 0.43 s /
  0.25 s (n1 RECORD:66).
- *Not timed quietly:* load average 3.4 to 4.1 (n1 RECORD:41-42).
- *Already chosen in practice:* W1, assigned before this critique, builds form K for every part.

*Change:*
- Restate the options as:
  - state in the kernel (K);
  - state in Cells (C);
  - K plus detail Cells backed by formulas, evaluated on request and checked against kernel rows (hybrid).
- W6 makes the **whole** of form C native: the four remedies everywhere and a sparse index.
- Time K and C in one quiet campaign: whole-run wall, first run and repeat, at 100 and 5,000, live, exported and
  compiled.
- Compare parts in Ir only.
- Score every criterion in the row: speed, transparency, memory, live usability, rebuild for each book, and
  exactness under B1.
- State in the plan that W1 is specific to form K, and ask the owner to accept that.

## Major

**M1. D3's threshold is "detectably faster", not "clearly faster".**
It ignores how much the difference matters, ignores the first run (what counts for many scenarios), and puts no
weight on transparency. Decision and funding, 17.0 against 30.7 ms, is 1.8x but under 2 % of a first run with path
and load. Earlier practice used a 15 % bar (`p0/X1-SPEC.md:413-414`); the 5,000 repeat band is 50.3 to 67.3 ms
(n3), about ±15 %.

*Proposal:* the kernel form wins if the whole run is at least 2x faster at 5,000 on both the first run and the
repeat, **and** the saving is at least 5 % of the whole first-run wall time (path and load included), or if form C
misses a target. Report a transparency inventory beside it: which quantities are Cells with precedents, and what a
user can override without a compiler.

**M2. Row 9's proposal contradicts direction 5j.**
Direction 5j says "a Python callable is for prototyping". Row 9 proposes rule logic in Python, and W3 builds only
that option. Row 8 also lists "plain Python functions" as an option.

*Change:* W3 also builds the Milestone I rule as compiled Cells, or as a kernel, for its logic and inputs. Otherwise
put the exception to the owner as a D decision.

**M3. "Bermuda under 1 s" is silently read as "path given".**
Untimed: PathData 0.15 to 0.18 s, pools 0.3 s (n2), module load about 0.3 s (s0a RECORD:328). From a fresh
process, about 1.3 to 1.6 s [inferred]. The reading is the owner's call. K1 is a difference of scope: N3's 0.87 to
1.0 s is `ref.setup` plus N1's `path_arrays` (`n3/run3.py:53-56`), parts 7 and 8 together; adding N2's set-up
(0.229 s) counts set-up twice.

*Change:* add a D decision for the scope of the Bermuda target, and define parts 7 and 8 by named steps.

**M4. Section 7 and W5 ask for "named timers summing to wall" for parts 1 to 5.**
In a native month loop with no Python per month there is no boundary where a timer can go.

*Change:* name the method. Either use Ir per part with a ns-per-Ir calibration checked against wall time, or build
cycle counters into a separate instrumented kernel. Report them as approximate.

**M5. The "no Python" test in section 7 leaves out the calls that failed form C.**
It does not list `_Py_dict_lookup` (5,190 per month), `PyErr_Occurred` (7,184), `PyTuple_New` or `PyDict_*`
(n1 RECORD:103).

*Change:* pass means zero calls into libpython per month, with an explicit list of allowed exceptions.

**M6. Choices missing from the register.**
- Numerical contract (B1).
- Public interface of the shipped modules: Cell and Reference names, and item keys (K2 keys items by a float,
  `Run[float(b)]`; W2 adds path).
- Item lifecycle and memory release: 28.5 MB of kernel book per run, 106 MB of table per path. W2's 1,000 path
  items need deletion, which is not established for compiled models.
- Time grid other than monthly: `DPM = 365.25/12` and `T` are fixed (`kbook.pyx:57`; `ARCHITECTURE.md` C15).
- Instrument and position data model.
- What works with no compiler, with prebuilt kernels.
- Testing strategy: captures as fixtures, CI without valgrind.
- Debugging a compiled model: `noexcept` kernels segfaulted twice (n1 RECORD:173-175; n2).
- Versioning of compiled artefacts: `.pxd` ABI, vtable slot, builds per interpreter.
- "Revalue at a node under a shock" from Milestone I's framework interface (`ARCHITECTURE.md:452-459`).
- Row 20 lacks a scenario axis inside the kernels (`ARCHITECTURE.md` C11) and DV01's native collect over path
  items.

**M7. Earlier findings dropped without a disposition.**
- v9 row 2's adoption rule for the per-path table (at least 30 % less, at no more than 200 MB per path) is gone
  from row 6. This is v8 finding 7 again.
- Native-plan critique 13 said the DV01 pattern is the default and form K is used only on measured need with owner
  decision. Native analysis B3a (line 295) required every part to be measured in both forms. v10 reverses both.
- v8 finding 5 (targets trivial or unreachable) is back. Native figures are 10 to 100x below the targets for parts
  2 to 4, so those targets decide nothing. Part 8's 0.3 s is probably out of reach: liability load is 0.21 to
  0.24 s and module load about 0.3 s, before the path.

*Change:* restate the table's adoption rule, give each of these a disposition, and reset the targets to the native
baseline.

**M8. Two rows are "Decided" on thin grounds.**
- Row 5 is "forced by the compiler", but direction 4 allows changing modelx-cython. Invalidation, and deleting
  items, are platform options that were not considered.
- Row 4 (Cython) is decided before W7 shows that prebuilt kernel wheels work, and the OpenBLAS glob in the kernel
  is Linux-only.

*Change:* make both Provisional, closed by W7 and W2.

**M9. Sequencing and sizes.**
- W2 changes `PathTab`, the fill and the contexts, which live in `kbook.pyx` (lines 10-15, 30-44), owned by W1.
  "Depends on: none" is false.
- 4 cores: W2's 4-worker throughput and the 4-thread fill use all of them; a −O3 build (130 s) under quiet-run
  blocks the other slot. N2 recorded another worker's jobs outside the lock.
- No base kernel named: N3 linked N1's form K, N2's K2 diverged; no package merges K2 with KL.
- W1 (L, eight features) is on the critical path of W3, W4, W5, W10 and Gate 1: split into W1a (registry,
  merges) and W1b. W2 and W7 are L, not M.
- The 1,000-instrument sample has no owner before W2 and W4. No gate says what happens on failure.

## Minor

- m1. E8 says "34x (book update), repeat at 5,000". 34x is the first run; the repeat is 21x (`parts.json`, and
  W6's own text).
- m2. The section 6 repeat targets add up to 0.35 s, against a total of "at most 0.3".
- m3. Some conflicts are stale. K4: `p1/x16/RECORD.md` exists. K2: N2 no longer allocates context memos.
- m4. Row 3 says the kernels are "marked free-threading compatible". No such directive is in `kbook.pyx` or
  `setup.py`; E16 relied on `-X gil=0`.
- m5. D2 is a false choice. Trials can be proved bit-equal at given amounts (amount and digest per trial)
  whatever the solve tolerance. The default should be the 1e-7 solve, since f10's answer is 9.4e-7 off.
- m6. D4's default (book value not built) reverses v9 row 19's proposal ("needed by seasoned purchases") without
  saying so.
- m7. Moving the outsider test (R5) to Milestone III is the owner's scope call. Add it as a D decision.
- m8. `experiments/m2/STATUS.md` still cites plan v7 and lists none of S0a, N1 to N3 or W1. The skeleton of
  `decisions/M2-architecture.md` has 16 components, against 28 register rows.
- m9. Section 2 marks E8 as "M". It is apportioned by Ir, and form C's split is "approximate" (n1 RECORD:76).

## Checked and found correct

Against raw files or records: E1 to E5 (s0a); E7, E10, E13 (`n1/results/summary.json`); E8's four pairs of
figures (`parts.json`); E15, E16, E19, E20 (n2); E21 to E26 (n3); E29 (f8); row 8's "seven of 20 rules"
(`X1-SPEC.md:507`); row 15's sizes.

## Not checked

`p1` raw files other than f8; `pc*` raw files; E30 to E33, E36, E37; `m2opt`; whether compiled items can be
deleted; OpenBLAS on other CPUs; RESULTS-M1 in depth.
