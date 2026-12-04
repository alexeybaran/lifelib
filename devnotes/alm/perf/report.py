"""Builds REPORT.md: the text below with its tables and figures filled from results/
(results/tables.md, results/attribution.json, results/min_units/attribution.json, the plain
runs' JSON), so that every number in the report comes from a file under results/.

usage: python report.py            (after attribute.py and ATTR_MERGE=min attribute.py)
"""
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE / 'results'
A = json.load(open(RES / 'attribution.json'))
AMIN = json.load(open(RES / 'min_units' / 'attribution.json'))
TABLES_MD = (RES / 'tables.md').read_text()
T = A['tables']

TEMPLATE = r'''# Where the run time goes: W1, the Bermuda trial and W1 with ABS

*Bottom-up attribution of the asset/ALM prototype's run time: unit cost x number of
executions, measured apart, added up, and checked against the full-size runs.*

Every number below comes from a file under `devnotes/alm/perf/results/`: the tables are
copied from `results/tables.md`, the rest is read from `results/attribution.json` and the raw
JSON it reads (file named where it matters); `report.py` builds this page from them. Seconds
are single-core seconds on this machine (4 cores, 15 GB; every measurement in a fresh
process pinned to core 0). "Measured" is the median of the plain (uninstrumented) runs.

## In short

* **The prediction closes.** Summing calls x (fixed cost + cost per item x items) over the
  components, against the measured medians: W1 run 0 (rule) compiled {{T:w1_r0_compiled}};
  W1 run 2 (LP) compiled {{T:w1_r2_compiled}}; exported {{T:w1_r0_exported}} and
  {{T:w1_r2_exported}}; the Bermuda trial proxy's run 16 {{T:trial_r16_compiled}}; W1 with
  ABS run 0 {{T:w1abs_r0_compiled}}. Two runs miss the 10 % target: the trial proxy's run 15
  {{T:trial_r15_compiled}}, and W1 with ABS run 2 {{T:w1abs_r2_compiled}}, whose median
  includes the host's slow spells (its two repeats on a quiet machine, {{ABSR2QUIET}}, sit
  on the prediction).
* **A Bermuda trial is decision-time analytics plus per-cohort monthly work.** Of the
  {{RUN16}} s run phase of a trial, the work done at the 49 decisions (expected ladders, unit
  tables, the rule and its shared steps, valuation with risk of the held cohorts, the cached
  candidate pools) takes {{DEC}} s; the work per held cohort per month (valuation, receipts,
  derivative margin, collateral) {{MON}} s; the model's own Cell code {{CELLS}} s.
* **Compiling pays only in the liabilities**: {{LIABEX}} s exported against {{LIABCY}} s
  compiled per W1 run 0 ({{LIABEV}} million liability Cell evaluations). The portfolio run is
  library-bound and takes the same time exported and compiled ({{RUNEX}} s and {{RUNCY}} s
  in run 0). A Bermuda trial does not repeat the liabilities (computed once per path), so
  compiling does not shorten a trial.
* **In W1 with ABS the loan kernel is more than half of the run**: {{LKMEAS}} s of
  {{ABSR0}} s in run 0 ({{LKCALLS}} calls, {{LKLVM}} million loan-view-months projected,
  about {{LKNS}} ns each); the waterfall and other supplier Cells {{ABSCELLS}} s; the tranche
  leg books {{ABSBOOKS}} s.

## 1. The runs, component by component

*How to read the tables.* One row per component, a piece of work the model repeats. *Unit
of work*: what one call is and what its items are. *Fixed cost per call* and *cost per
item*: `a` and `b` of time per call = `a + b x N`, measured apart from the run (direct calls
or a separate small model, section 5), averaged over the run's calls (they depend on the
month, the cohort's age and the instrument mix; for a decision component, per decision).
*Calls observed / expected*: counted in the run / derived from the model's structure ("-":
no simple exact formula). *Predicted* = sum over the run's calls of `a + b x N`. *Measured*:
the plain runs' phase medians split in the proportions of the instrumented runs. Seconds are
each component's own (exclusive) time. "(!)" marks a difference above 20 % and at least
0.05 s; section 6 says why.

{{TABLE:W1 run 0 (rule), compiled}}

{{TABLE:W1 run 2 (LP), compiled}}

{{TABLE:W1 run 0 (rule), exported (pure Python)}}

{{TABLE:W1 run 2 (LP), exported (pure Python)}}

The Bermuda trial proxy runs run 15 and then run 16 in one process, as a trial does once its
path is set up: run 16 reuses every path-level Cell (market, liabilities, the opening book's
valuations, the struck candidate pools), so its market, liabilities and opening receipts are
zero and its candidate pool has no strike (0 expected); the pool row's calls are valuations
of the cached pools. A Bermuda trial reads cash, shortfall, plan and value
(`results/context/bermuda_m1.json`), not `month_row`: **the read-back rows are not part of a
trial**, and a trial's seconds are the run phase only ({{RUN16}} s; section 3). The trial
proxy has a haircut rule (W1 has none): its "haircut clock" row.

{{TABLE:Bermuda trial proxy, run 16 after run 15 (the trial), compiled}}

{{TABLE:Bermuda trial proxy, run 15, compiled}}

W1 with ABS (ABS-3 at W1 size: {{ABSSTRUCT}}), compiled. The core's phases are predicted as
W1's run of the same strategy (one row per phase); the ABS supplier's rows are its own
components: per loan per month (the loan kernel: one call per deal on the realised path and
one per node, items = loan x view x month projected), per deal per node (leg books, tranche
valuation, risk at risk nodes), the waterfall per view x month x tranche (the supplier
Cells).

{{TABLE:W1 with ABS, run 0 (rule), compiled}}

{{TABLE:W1 with ABS, run 2 (LP), compiled}}

The loan kernel's prediction by kind of call: {{LOANKERNEL}}.

## 2. Overall residuals

| Run | Measured median s (min - max, repeats) | Predicted s | Residual | Predicted with the fastest bench run (sensitivity) |
|---|---|---|---|---|
{{TOTALS}}

The last column redoes the prediction with, for every direct-call point, the fastest of the
three bench runs instead of the middle one (`results/min_units/`). The bench has slow spells
too: between its three runs the same point differs by {{SPREAD}}
(`attribution.json: direct_call_runs`).

## 3. Ranked conclusions: seconds at stake

*Per trial*: the measured seconds of each component in run 16's run phase (the trial proxy,
{{RUN16}} s median). *Per nine-path best estimate*: x {{TRIALS}} trials (the rule's count in
the M-1 record, `results/context/bermuda_m1.json`) in CPU seconds, and / {{WORKERS}} workers
in wall seconds. The proxy's trial is a little slower than a Bermuda trial ({{RUN16}} s
against {{BMTRIAL}} s per trial in the M-1 record), so scale these down by about
{{BMSCALE}} %; {{RUN16}} s x {{TRIALS}} / {{WORKERS}} = {{BMPRED}} s against the record's
{{BMWALL}} s wall.

| Rank | Component | Seconds per trial | CPU s per best estimate | Wall s per best estimate ({{WORKERS}} workers) |
|---|---|---|---|---|
{{STAKES}}

In order of seconds at stake:

1. **Expected ladders at decisions** ({{S:Expected ladders}}). One call per held cohort per
   decision ({{C16:Expected ladders}} per trial): each cohort's expected cash flows bucketed
   for the decision, {{AB16:Expected ladders}}. It grows with cohorts held x decisions x
   packages per cohort.
2. **The rest of the decision**: unit tables, the rule, its shared steps (posting, buffer,
   mandate objects), valuation with risk of the held cohorts, the cached candidate pools.
   With the ladders, {{DEC}} s of the {{RUN16}} s, {{DECWALL}} s of a best estimate's wall
   time. The unit tables are mostly fixed cost per cohort per decision ({{AB16:Unit tables}}).
3. **The model's own Cell code** ({{S:Model code in the run (Cells)}}; {{C16:Model code in the run (Cells)}}
   Cell evaluations). It costs about the same exported and compiled ({{CELLSEX}} s and
   {{CELLSCY}} s in W1 run 0): the compiled Cells spend their time in the Python/Cython
   library they call.
4. **Monthly work per held cohort** (valuation of the book, receipts, derivative margin and
   stresses, collateral and netting: {{MON}} s per trial, {{MONWALL}} s of wall time).
   {{C16:Monthly valuation of the book}} cohort-months per trial; the fixed cost per call
   (valuation: {{AB16:Monthly valuation of the book}}; receipts: {{AB16:Receipts per cohort per month}})
   is a large share because the purchased cohorts are small, and these small calls run
   1.5-3 x slower in the run than in a hot loop (section 6).
5. **Trades and the haircut clock**: trade application ({{S:Trade application}}); the haircut
   rules' months held per cohort per month ({{S:Haircut clock (months held)}}; {{C16:Haircut clock (months held)}}
   calls of {{AB16:Haircut clock (months held)}}; the trial proxy only).

Outside a trial, for a single W1 run: the **read-back** (`month_row` after the run) is
{{RB0}} s of W1 run 0 ({{RB0PCT}} %) and {{RB2}} s of run 2; the **liabilities** {{LIABCY}} s
compiled and {{LIABEX}} s exported; scenario path and market about 0.5 s; load and bind
0.3-0.4 s. In W1 with ABS the **supplier** ({{ABSPHASE}} s median) is path-level and computed
once per path; it is not repeated by a trial.

## 4. The scaling formula and its validation

The run time of W1-like runs as a function of their size, from W1's predicted components
grouped by what drives them (`attribution.json: scaling`): each component's seconds over its
driver's quantity in W1; components with a per-call and a per-item part are split between
held cohort-months and held package-months.

| Driver | Quantity in W1 (run 0 / run 2) | Run 0 (rule): seconds per unit | Run 2 (LP): seconds per unit |
|---|---|---|---|
{{SCALING}}

Run time = sum over drivers of quantity x seconds per unit. The cost per package-month
differs between the strategies (they hold different instruments and different cohort sizes),
so the formula is per strategy.

Validated on W1 at three other sizes that were run (opening packages N, months T; three plain
runs each; `attribution.json: validation`):

| Size | Run | Measured median s (spread) | Component model s (residual) | Formula s (residual) |
|---|---|---|---|---|
{{VALIDATION}}

At N = 2,500, T = 600 and N = 5,000, T = 240 both stay within about 11 %. At N = 1,000,
T = 120 (a 2-second run) both over-predict by 15-22 %: there the fixed costs per call and per
run are a larger share, and the run itself is noisy.

## 5. Method

**Components and units of work.** Every component is a piece of work the model repeats: one
call of a library function (value one cohort at one month, build one unit table, decide
once), one Cell evaluation, one liability valuation, one loan-kernel projection. Its time per
call is fitted as `a + b x N`: `a` the fixed cost of a call, `b` the cost per item (a package,
a candidate, a model point x month, a loan x view x month), `N` the items of that call.

**Unit costs, measured apart from the full-size runs.**

* *Direct calls* (`units_lib.py`): W1 compiled runs to month 300 (rule, then LP) while real
  calls are captured: the opening cohort at several months, the run's own purchased cohorts
  at several ages, the struck candidate pool at decisions 11, 119 and 299, three decisions of
  each strategy, market contexts. Each captured call is repeated on its first N = 1, 10, 100,
  1,000 and 5,000 packages (every per-package and per-leg argument cut alike), by instrument
  family as well, in loops of at least 20 ms, 5 repeats, the minimum kept; the decisions are
  re-decided on their captured inputs with the candidates cut to 10, 100, 1,000 and all. The
  bench runs three times in fresh processes; the middle run per point is used (the fastest as
  a sensitivity). Fit quality, R² median by function (`attribution.json: direct_call_fit_quality`):
  {{FITQ}}; the worst relative residuals are at the one-package points.
* *Separate small models*: a tiny model of the modelx machinery (`units_cells.py`: a Cell
  evaluation, a cache hit, an item space, exported and compiled); W1 at 1,000 packages and
  120 months (`sizes.py`: the library functions without a direct-call bench, and the Cells'
  cost per evaluation = the compiled run's time outside every library call over the exported
  twin's evaluations); the small W1-ABS model (T = 48, 12-loan deals: the supplier Cells' cost
  per evaluation and its library calls).
* *Direct calls on the full model, one item at a time*: the liabilities at 7 closes
  (`units_liab.py`, fitted against model point x months projected), the read-back's Cells at
  25 sample months (`units_readback.py`), the loan kernel (`units_abs.py`: deal runs and node
  runs with one and seven views at node months 0-240, loans cut to 1-1,000, fitted
  `a + c1 x loan-months + c2 x loan-view-months`; {{LKFIT}}).

**Counts.** `instr.py` wraps every library function the Cells call (calls, exclusive seconds,
items, the month, the cohort's origin and age, the caller, the instrument family) and, on the
exported model only, every Cell formula (evaluations = cache misses). The compiled model
cannot be counted from inside (its Cells are compiled code with no Python frame per
evaluation), so its Cell evaluations are those of the exported model on the same inputs: the
compiled package is generated from the same formulas and caches, and compiled and exported
agree to the last digit over 600 months, so the same Cells are evaluated the same number of
times. Library calls of the compiled runs are counted directly.

**Expected counts** come from the model's structure read after the run: the cohorts held
before and after each month, the decisions, the stresses (2), the shared opening cohort (its
valuations are path-level Cells), the deals and their nodes (the nodes counted on the
exported twin). Where a formula exists, observed and expected agree exactly (for example
{{EXACT}}).

**Measured seconds per component.** Every phase (market, liabilities, opening receipts, run,
read-back, ABS supplier) is timed in plain runs (no instrumentation; 3 repeats, 5 for W1 with
ABS; median). Within a phase the seconds are split in the proportions of the instrumented runs
after removing the instrumentation's own cost ({{WRAPPER}}; `attribution.json: wrapper_cost`).
Code outside every wrapper (the Cells' own work in a compiled run) is the phase less the
wrapped calls. The liabilities' split is timed in the plain runs themselves.

**Predicted seconds** = sum over the run's calls of `a + b x N`, with `a` and `b` read at the
call's month or cohort age and family mix; for functions without a direct-call bench, the
small model's `a + b x N`; for the Cells, evaluations x cost per evaluation on the small
model.

**Machine speed.** Before every job since the W1-ABS reruns, a fixed probe (a pure-Python
loop and a numpy sum) is timed and logged (`results/probe.jsonl`), to tell a slow machine from
a slow model.

## 6. Limits, flagged residuals, and what could not be attributed

* **The host has slow spells.** {{PROBE}} An earlier set of W1-ABS run 2's runs, made before
  the probe existed, is kept in `results/abs/noisy_first_set/`. The trial proxy's run 16 has a
  {{R16SPREAD}} % spread over its three repeats. Read differences of 10-15 % in a single run
  as within noise.
* **Small calls cost more inside the run than in a hot loop.** Most flagged rows (receipts,
  collateral and netting, market contexts, derivative margin, trade application, the
  decision's shared steps) are small per-call functions measured 25-70 % above prediction.
  The same calls in the run against a hot loop (`attribution.json: in_run_vs_hot_r0`):
  {{HOT}}. Between two calls on one cohort the run touches every other cohort and its model
  state, so a call starts with cold caches; timing the same calls after reading 4-256 MB
  between calls (`results/units/cold_w1.json`) brackets this from above. It is not modelled.
  The garbage collector is not the cause ({{GC}} s in W1 run 0's run phase;
  `attribution.json: side.gc`).
* **Rows predicted too high**: unit tables and the rule's decision in the trial; their benches
  rebuild or re-decide on a captured state, which is not the run's.
* **Compiled Cell evaluations are inferred** from the exported twin (exact by construction,
  not counted in the compiled run), and their cost per evaluation from the small model.
* **ABS.** The supplier Cells are predicted at {{ABSEVNS}} ns per evaluation from the small
  model (T = 48, 12-loan deals) and measured at about {{ABSEVNSRUN}} ns in the run
  ({{ABSEV}} million evaluations), probably the longer arrays at T = 600. The leg books:
  {{LBCALLS}} calls against {{NBEV}} Node.book evaluations; the difference is not explained by
  the structure, and their per-call cost captured early in the supplier is below the in-run
  cost. The loan kernel: the cost per loan depends on how many loans in a call share a
  prepayment key and how long they run; the fit's worst residual on calls of 100 loans or more
  is {{LKWORST}}. The fit is unweighted (the run's calls are large); its intercept is not the
  time of a one-loan call.
* **W1 with ABS run 2's portfolio run** measures {{ABSR2RUN}} s (median) against W1 run 2's
  predicted {{W1R2RUNPRED}} s; its two quiet repeats are {{ABSR2RUNQUIET}} s. The supplied ABS
  rows add some calls of the decision functions; the rest is not attributed.
* **Load and bind of W1 with ABS** is not predicted (it loads the exported W1-ABS to bind its
  inputs).
* **The trial proxy is one path in one process**; a Bermuda best estimate runs nine paths on
  four workers. The per-best-estimate seconds are inferred (x {{TRIALS}}, / {{WORKERS}}), not
  measured.
* **Not run**: W1 with ABS at another size (its scaling with deals and loans is not
  validated); the exact (LP) Bermuda trial.
* **Commit trailers**: the commits carry the trailers the task specified (Claude Fable 5.2);
  the session's harness asked for a different model name in that line.

## 7. Reproduce

`bash devnotes/alm/perf/rerun.sh` (builds under `$ALM_BUILD`, then `measure.sh core`,
`measure_abs.sh`, `attribute.py`, `report.py`; resumable: a job whose result file exists is
skipped; about 1.5 hours). `PROGRESS.md` has the environment and the resume steps. Scripts:
`full_run.py` (plain, instrumented, Cell-count and gc runs), `abs_run.py`, `instr.py`,
`units_*.py`, `sizes.py`, `probe.py`, `attribute.py`, `report.py`.
'''


def f2(x):
    return f'{x:.2f}'


def table(title):
    i = TABLES_MD.index(f'### {title}\n')
    j = TABLES_MD.index('**Total**', i)
    j = TABLES_MD.index('\n', j)
    return TABLES_MD[i:j].replace('### ', '#### ', 1)


def tot(tag):
    t = T[tag]
    r = t['residual_pct']
    word = 'short' if r > 0 else 'over'
    return f"{f2(t['predicted_total_s'])} s against {f2(t['measured_total']['median'])} s ({abs(r):.1f} % {word})"


def row(tag, comp):
    for r in T[tag]['rows']:
        if r['component'] == comp:
            return r
    return None


def us(x):
    if x is None or x != x:
        return '-'
    if x >= 1e-3:
        return f'{x * 1e3:.2f} ms'
    if x >= 1e-6:
        return f'{x * 1e6:.1f} µs'
    return f'{x * 1e9:.0f} ns'


def main():
    out = TEMPLATE
    st = A['stakes_trial']
    S = {r['component']: r for r in st['rows']}
    bm = json.load(open(RES / 'context' / 'bermuda_m1.json'))
    rep = {}
    t16 = T['trial_r16_compiled']
    rep['RUN16'] = f2(st['run_phase_s'])
    dec = ['Expected ladders', 'Unit tables', 'Decide: rule', 'Decide: shared steps (posting, buffer, mandate objects)',
           'Held cohorts: valuation with risk', 'Candidate pool: strike and valuation']
    mon = ['Monthly valuation of the book', 'Receipts per cohort per month', 'Derivative valuation (margin, stresses)',
           'Collateral and netting']
    D = sum(S[c]['per_trial_s'] for c in dec if c in S)
    M = sum(S[c]['per_trial_s'] for c in mon if c in S)
    rep['DEC'], rep['MON'] = f2(D), f2(M)
    rep['DECWALL'] = f'{D * st["trials"] / st["workers"]:.1f}'
    rep['MONWALL'] = f'{M * st["trials"] / st["workers"]:.1f}'
    rep['CELLS'] = f2(S['Model code in the run (Cells)']['per_trial_s'])
    rep['TRIALS'], rep['WORKERS'] = str(st['trials']), str(st['workers'])
    rep['BMTRIAL'] = f2(bm['rule']['s_per_trial'])
    rep['BMWALL'] = f"{bm['rule']['wall_s_4_workers']:.1f}"
    rep['BMSCALE'] = f"{100 * (1 - bm['rule']['s_per_trial'] / st['run_phase_s']):.0f}"
    rep['BMPRED'] = f"{st['run_phase_s'] * st['trials'] / st['workers']:.1f}"
    w0e, w0c = T['w1_r0_exported'], T['w1_r0_compiled']
    rep['LIABEX'], rep['LIABCY'] = f2(w0e['phase_plain']['liabilities']), f2(w0c['phase_plain']['liabilities'])
    rep['RUNEX'], rep['RUNCY'] = f2(w0e['phase_plain']['run']), f2(w0c['phase_plain']['run'])
    rep['LIABEV'] = f"{A['side']['liab_evaluations'] / 1e6:.1f}"
    rep['CELLSEX'] = f2(row('w1_r0_exported', 'Model code in the run (Cells)')['measured_s'])
    rep['CELLSCY'] = f2(row('w1_r0_compiled', 'Model code in the run (Cells)')['measured_s'])
    ab0 = T['w1abs_r0_compiled']
    lk = row('w1abs_r0_compiled', 'ABS: loan kernel')
    rep['LKMEAS'] = f2(lk['measured_s'])
    rep['ABSR0'] = f2(ab0['measured_total']['median'])
    rep['LKCALLS'] = f"{int(lk['calls_observed']):,}"
    lkd = ab0['loan_kernel']
    rep['LKLVM'] = f"{lkd['loan_view_months'] / 1e6:,.0f}"
    rep['LKNS'] = f"{lk['measured_s'] / lkd['loan_view_months'] * 1e9:.0f}"
    cells_row = row('w1abs_r0_compiled', 'ABS: supplier Cells (deal, node, view waterfall)')
    rep['ABSCELLS'] = f2(cells_row['measured_s'])
    rep['ABSBOOKS'] = f2(row('w1abs_r0_compiled', 'ABS: tranche leg books')['measured_s'])
    s_ = ab0['structure']
    rep['ABSSTRUCT'] = (f"{s_['deals']} deals, {s_['loans']:,} loans, {s_['nodes']:,} node runs of the loan "
                        f"kernel, {s_['risk_nodes']} risk nodes, {s_['rate_views']} rate views")
    p = lkd['parts']
    rep['LOANKERNEL'] = (f"{lkd['deal_calls']} deal runs {f2(p['deal'])} s, "
                         f"{lkd['node_calls'] - lkd['risk_node_calls']:,} node runs with one view "
                         f"{f2(p['node_one_view'])} s, {lkd['risk_node_calls']} node runs with seven views "
                         f"{f2(p['node_several_views'])} s (in all {lkd['loan_months'] / 1e6:,.1f} million "
                         f"loan-months, {lkd['loan_view_months'] / 1e6:,.1f} million loan-view-months; "
                         f"`attribution.json: tables.w1abs_r0_compiled.loan_kernel`)")
    # W1-ABS run 2 quiet repeats: the plain runs whose probe was quiet
    probe = {}
    for line in open(RES / 'probe.jsonl'):
        d = json.loads(line)
        probe[d['label']] = d
    qmin = min(l['python_s'][0] for l in probe.values())
    quiet = []
    for k in range(1, 10):
        f = RES / 'abs' / f'w1abs_cy_r2_plain_{k}.json'
        if not f.exists():
            continue
        d = json.load(open(f))
        pr = probe.get(f.name)
        if pr and pr['python_s'][1] < 1.1 * qmin:
            quiet.append((d['phases']['total'] + d['load_s'], d['phases']['run']))
    rep['ABSR2QUIET'] = ' and '.join(f'{x[0]:.2f} s' for x in quiet) or 'none'
    rep['ABSR2RUNQUIET'] = ' and '.join(f'{x[1]:.2f}' for x in quiet) or 'none'
    ab2 = T['w1abs_r2_compiled']
    rep['ABSR2RUN'] = f2(ab2['phase_plain']['run'])
    rep['W1R2RUNPRED'] = f2(row('w1abs_r2_compiled', 'Portfolio run (as W1, plus the supplied rows)')['predicted_s'])
    rep['ABSPHASE'] = f2(ab0['abs_phase']['median'])
    noisy = [l for l in probe.values() if l['label'].startswith('w1abs_cy_r2_plain')]
    slow = [l['python_s'][1] for l in noisy if l['python_s'][1] >= 1.1 * qmin]
    rep['PROBE'] = (f"The probe's Python loop takes {qmin:.3f} s at best (`results/probe.jsonl`); before "
                    f"W1-ABS run 2's slow repeats its median over five tries was "
                    f"{min(slow) if slow else 0:.3f}-{max(slow) if slow else 0:.3f} s, and those runs' totals are "
                    f"10-16 s above the quiet repeats.")
    rep['R16SPREAD'] = f"{t16['measured_total']['spread_pct']:.0f}"
    rb0 = row('w1_r0_compiled', 'Read-back: Cells (limit check and the rest)')['measured_s'] + \
        row('w1_r0_compiled', 'Read-back: library')['measured_s']
    rb2 = row('w1_r2_compiled', 'Read-back: Cells (limit check and the rest)')['measured_s'] + \
        row('w1_r2_compiled', 'Read-back: library')['measured_s']
    rep['RB0'], rep['RB2'] = f2(rb0), f2(rb2)
    rep['RB0PCT'] = f"{100 * rb0 / w0c['measured_total']['median']:.0f}"
    # totals
    names = [('w1_r0_compiled', 'W1 run 0 (rule), compiled'), ('w1_r2_compiled', 'W1 run 2 (LP), compiled'),
             ('w1_r0_exported', 'W1 run 0, exported'), ('w1_r2_exported', 'W1 run 2, exported'),
             ('trial_r15_compiled', 'Trial proxy run 15'), ('trial_r16_compiled', 'Trial proxy run 16 (the trial)'),
             ('w1abs_r0_compiled', 'W1 with ABS run 0'), ('w1abs_r2_compiled', 'W1 with ABS run 2')]
    L = []
    for tag, nm in names:
        t, tm = T[tag], AMIN['tables'][tag]
        mt = t['measured_total']
        L.append(f"| {nm} | {f2(mt['median'])} ({f2(mt['min'])} - {f2(mt['max'])}, {mt['n']}) | "
                 f"{f2(t['predicted_total_s'])} | {f2(t['residual_s'])} s ({t['residual_pct']:.1f} %) | "
                 f"{f2(tm['predicted_total_s'])} ({tm['residual_pct']:.1f} %) |")
    rep['TOTALS'] = '\n'.join(L)
    sp = A['direct_call_runs']['spread_between_runs']
    rep['SPREAD'] = (f"{sp['median_pct']:.0f} % at the median and {sp['p90_pct']:.0f} % at the 90th percentile "
                     f"({sp['points']} points)")
    # stakes
    L = []
    rows = sorted([r for r in st['rows'] if r['per_trial_s'] >= 0.005], key=lambda r: -r['per_trial_s'])
    for i, r in enumerate(rows, 1):
        L.append(f"| {i} | {r['component']} | {r['per_trial_s']:.3f} | {r['per_best_estimate_cpu_s']:.1f} | "
                 f"{r['per_best_estimate_wall_s']:.1f} |")
    tt = sum(r['per_trial_s'] for r in rows)
    L.append(f"| | **All** | **{tt:.3f}** | **{tt * st['trials']:.1f}** | **{tt * st['trials'] / st['workers']:.1f}** |")
    rep['STAKES'] = '\n'.join(L)
    for c in S:
        r = row('trial_r16_compiled', c)
        out = out.replace('{{S:' + c + '}}', f"{S[c]['per_trial_s']:.2f} s per trial, "
                          f"{S[c]['per_best_estimate_wall_s']:.1f} s of a best estimate's wall time")
        if r:
            out = out.replace('{{C16:' + c + '}}', f"{int(r['calls_observed']):,}" if r['calls_observed'] else '-')
            a, b = r.get('a'), r.get('b')
            txt = us(a) + (' per call' if not r.get('per_decision') else ' per decision')
            if b is not None and b == b and b > 0:
                txt += f' plus {us(b)} per item'
            out = out.replace('{{AB16:' + c + '}}', txt)
    # scaling
    desc = {'run': 'per run (load and bind)', 'month': 'per month (market, read-back per month, Cells, plan checks)',
            'point_month': 'per liability model point x month (Actual)',
            'liab_N': 'per liability model point x month projected at the closes',
            'close': 'per close', 'opening_package': 'per opening package (opening receipts)',
            'cohort_month': 'per held cohort x month (fixed cost of the monthly calls)',
            'package_month': 'per held package x month (cost per package of the monthly calls, read-back)',
            'decision': 'per decision (ladders, unit tables, pool, decide, risk)'}
    sc0, sc2 = A['scaling']['r0'], A['scaling']['r2']
    L = []
    for k in ('run', 'month', 'point_month', 'liab_N', 'close', 'opening_package', 'cohort_month', 'package_month', 'decision'):
        if k in sc0:
            q0, q2 = sc0[k]['quantity'], sc2.get(k, {}).get('quantity')
            qs = f'{q0:,.0f}' if q0 == q2 else f'{q0:,.0f} / {q2:,.0f}'
            u2 = sc2[k]['per_unit'] if k in sc2 else None
            L.append(f"| {desc[k]} | {qs} | {us(sc0[k]['per_unit']) if sc0[k]['per_unit'] < 1 else f2(sc0[k]['per_unit']) + ' s'} | "
                     f"{(us(u2) if u2 < 1 else f2(u2) + ' s') if u2 is not None else '-'} |")
    rep['SCALING'] = '\n'.join(L)
    L = []
    for v in A['validation']:
        n, tt_ = re.match(r'n(\d+)_t(\d+)', v['size']).groups()
        L.append(f"| N = {int(n):,}, T = {tt_} | {v['run']} | {f2(v['measured']['median'])} ({v['measured']['spread_pct']:.0f} %) | "
                 f"{f2(v['component_model_s'])} ({v['component_residual_pct']:.1f} %) | "
                 f"{f2(v['formula_s'])} ({v['formula_residual_pct']:.1f} %) |")
    rep['VALIDATION'] = '\n'.join(L)
    fq = A['direct_call_fit_quality']
    rep['FITQ'] = ', '.join(f"{k} {v['r2_median']:.2f}" for k, v in fq.items())
    fits = ab0['abs_units']['fits']
    rep['LKFIT'] = ', '.join(f"{k} runs R² {v['r2']:.2f}" for k, v in fits.items())
    rep['LKWORST'] = ', '.join(f"{100 * v['max_rel_resid_100_loans_or_more']:.0f} % ({k} runs)" for k, v in fits.items())
    wc = A['wrapper_cost']
    rep['WRAPPER'] = (f"calibrated: {wc['self'] * 1e9:.0f} ns inside the wrapped frame and "
                      f"{wc['parent'] * 1e9:.0f} ns charged to the caller per wrapped call; the bookkeeping, "
                      f"{wc['bookkeeping'] * 1e9:.0f} ns per call, is timed and kept out of every frame")
    ex = []
    for tag, c in (('w1_r0_compiled', 'Monthly valuation of the book'), ('w1_r0_compiled', 'Derivative valuation (margin, stresses)'),
                   ('w1_r0_compiled', 'Unit tables'), ('w1abs_r0_compiled', 'ABS: loan kernel')):
        r = row(tag, c)
        ex.append(f"{c.lower()} {int(r['calls_observed']):,} / {int(r['calls_expected']):,}")
    rep['EXACT'] = '; '.join(ex)
    hot = A['in_run_vs_hot_r0']
    rep['HOT'] = '; '.join(f"{h['function']} on {h['cls']} cohorts {h['ratio']:.1f} x" for h in hot if h['calls'] >= 49)
    g = A['side']['gc']
    gk = [k for k in g if k.startswith('w1_cy_r0_gc')]
    rep['GC'] = '-'.join(sorted({f"{g[k]['0']['gc']['run']['s']:.2f}" for k in gk}))
    small = ab0['abs_small']
    rep['ABSEVNS'] = f"{small['per_eval'] * 1e9:.0f}"
    rep['ABSEV'] = f"{cells_row['calls_observed'] / 1e6:.1f}"
    rep['ABSEVNSRUN'] = f"{cells_row['measured_s'] / cells_row['calls_observed'] * 1e9:.0f}"
    lb = row('w1abs_r0_compiled', 'ABS: tranche leg books')
    rep['LBCALLS'], rep['NBEV'] = f"{int(lb['calls_observed']):,}", f"{int(lb['calls_expected']):,}"
    for k, v in rep.items():
        out = out.replace('{{' + k + '}}', v)
    for tag in T:
        out = out.replace('{{T:' + tag + '}}', tot(tag))
    for m in re.findall(r'\{\{TABLE:([^}]*)\}\}', out):
        out = out.replace('{{TABLE:' + m + '}}', table(m))
    left = re.findall(r'\{\{[^}]*\}\}', out)
    if left:
        raise SystemExit(f'unfilled: {left}')
    (HERE / 'REPORT.md').write_text(out)
    print('REPORT.md', len(out.splitlines()), 'lines')


if __name__ == '__main__':
    main()
