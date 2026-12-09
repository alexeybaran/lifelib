"""Allocate every hand-written machinery line of each pilot prototype to one capability of the
pilot's scope (PILOT-EVALUATION.md, "C9 on a like-for-like basis", rule 2).

Counting rule: the same as count_lines.py (non-blank, non-comment lines, docstrings excluded; the
same file manifest, read from the pilot branches with git, read-only).  Each line of a machinery
file (translator, runtime, drivers, build, per-model configuration and overlays) goes to exactly
one bucket, chosen by the rules below in this order: a line range of the file, then the function
the line is in (by name), then the file's default.  The rules are judgements written from reading
the code; where one function serves several capabilities (a generator's main emit routine) its lines
go to CORE ("translation core: K1-K6 inseparable") and the report says which capabilities it serves.

    python3 capabilities.py            # prints the tables, writes capabilities.json
"""
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import count_lines as CL  # noqa: E402

CAPS = {
    'K1': 'translate a single-Space SEC model from the neutral formulas (front end, types, Python-semantics helpers, per-model config)',
    'K2': 'items per policy (item classes, registry, pools, release)',
    'K3': 'memoisation of every Cell (cache types, memo wrappers, memo policy)',
    'K4': 'nested Spaces, references between items, shared Market items',
    'K5': 'table and data access (input loading, tables, ESG)',
    'K6': 'error raises',
    'K7': 'driver: a book on one and several workers, gathered totals (incl. output formatting)',
    'K8': 'change of one relationship (C1 overlay/patch mechanism and the overlay)',
    'K9': 're-run after a parameter change (C2)',
    'K10': 'explain one number (task F)',
    'K11': 'the build (build/run interface, package images, build scripts)',
    'CORE': 'translation core serving K1-K6 together (generator main routines, expression/statement translation)',
    'B': 'task B asset-step drivers and build (the asset step itself is counted apart)',
    'FIRST': 'first variant only (kept beside the scored tuned variant)',
    'MEAS': 'measurement, timing tables, step timers, counting tools (outside the capability list)',
    'TESTS': 'tests and check tools',
}
ORDER = ['K1', 'CORE', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'K8', 'K9', 'K10', 'K11', 'B', 'FIRST', 'MEAS', 'TESTS']

# rules: (path regex, selector, capability); selector None = file default,
# ('fn', name regex) = lines of matching functions, ('lines', a, b) = a line range (inclusive)
R = {
    'julia': [
        (r'^tools/py2jl\.py$', ('fn', r'^parse_patch$'), 'K8'),
        (r'^tools/py2jl\.py$', None, 'CORE'),
        (r'^src/Cells\.jl$', ('lines', 28, 30), 'K2'),
        (r'^src/Cells\.jl$', ('lines', 31, 137), 'K3'),
        (r'^src/Cells\.jl$', ('lines', 138, 172), 'K1'),
        (r'^src/Cells\.jl$', ('lines', 173, 178), 'K2'),
        (r'^src/Cells\.jl$', ('lines', 179, 281), 'K3'),     # SHARE/INLINE/COUNT refs, trivial_cells, cell_deps, release!/rekey!
        (r'^src/Cells\.jl$', ('lines', 282, 293), 'K10'),    # tracing for explain
        (r'^src/Cells\.jl$', ('fn', r'^memo_method$'), 'K3'),
        (r'^src/Cells\.jl$', ('fn', r'^itemref$'), 'K4'),
        (r'^src/Cells\.jl$', ('fn', r'^(space|model)$'), 'K2'),
        (r'^src/Cells\.jl$', None, 'CORE'),
        (r'^src/first/', None, 'FIRST'),
        (r'^src/ModelIO\.jl$', None, 'K5'),
        (r'^src/Common\.jl$', ('fn', r'^readbin$'), 'K5'),
        (r'^src/Common\.jl$', ('fn', r'^timing_record$'), 'MEAS'),
        (r'^src/Common\.jl$', None, 'K7'),
        (r'^src/explain\.jl$', None, 'K10'),
        (r'^src/asset_(driver|main)\.jl$', None, 'B'),
        (r'^src/(cellcheck|build_check)\.jl$', None, 'TESTS'),
        (r'^src/', None, 'K7'),
        (r'^Pilot\w+/', None, 'K11'),
        (r'^model/.*\.config\.json$', None, 'K1'),
        (r'^(run\.sh|Project\.toml|tools/install_julia\.sh)$', None, 'K11'),
        (r'^tools/', None, 'MEAS'),
    ],
    'rust': [
        (r'^tools/gen\.py$', ('fn', r'^(find_cheap|param_deps|cst|hashed|keyexpr|getset)$'), 'K3'),
        (r'^tools/gen\.py$', ('fn', r'^(item)$'), 'K2'),
        (r'^tools/gen\.py$', ('fn', r'^(ref_type|data_type|data_ref|load_model|m_cells)$'), 'K5'),
        (r'^tools/gen\.py$', None, 'CORE'),
        (r'^tools/(import_model\.py|port_unseen\.sh)$', None, 'K1'),
        (r'^tools/generate_all\.sh$', None, 'K11'),
        (r'^rt/src/rt\.rs$', ('lines', 1, 98), 'K3'),        # Cache1/2/3 (first-variant caches)
        (r'^rt/src/rt\.rs$', ('lines', 99, 202), 'K5'),
        (r'^rt/src/rt\.rs$', ('lines', 203, 226), 'K5'),     # Esg (P_t_T_path)
        (r'^rt/src/rt\.rs$', ('lines', 227, 268), 'K1'),
        (r'^rt/src/rt\.rs$', ('lines', 269, 782), 'K3'),
        (r'^rt/src/rt\.rs$', ('lines', 783, 788), 'K5'),
        (r'^rt/src/rt\.rs$', ('lines', 789, 820), 'K1'),     # PySum
        (r'^rt/src/rt\.rs$', ('lines', 821, 870), 'MEAS'),   # Cell-evaluation counts
        (r'^rt/src/rt\.rs$', None, 'K1'),
        (r'^rt/src/lib\.rs$', None, 'K1'),
        (r'^rt/src/util\.rs$', ('fn', r'^read_'), 'K5'),
        (r'^rt/src/util\.rs$', ('fn', r'^(write_f64|read_json|parse_hex|fmt_f64|hex_f64)$'), 'K7'),
        (r'^rt/src/util\.rs$', None, 'MEAS'),
        (r'^src/dv01\.rs$', ('fn', r'^run_rerun$'), 'K9'),
        (r'^src/explain\.rs$', None, 'K10'),
        (r'^src/', None, 'K7'),
        (r'^models/dv01_c1/', None, 'K8'),
        (r'^models/[^/]+/model\.json$', None, 'K1'),
        (r'^(run\.sh|Cargo\.toml|rt/Cargo\.toml|rust-toolchain\.toml)$', None, 'K11'),
        (r'^tools/', None, 'MEAS'),
    ],
    'dotnet': [
        (r'^gen/py2cs\.py$', ('lines', 1196, 1230), 'K8'),   # --patch-av-pp (incremental-build edit)
        (r'^gen/py2cs\.py$', ('fn', r'^(cheap_cells|total|reach|single_use_cells|on_cycle|small_arg)$'), 'K3'),
        (r'^gen/py2cs\.py$', ('fn', r'^(item_class|infer_item_return)$'), 'K2'),
        (r'^gen/py2cs\.py$', ('fn', r'^(space_item)$'), 'K4'),
        (r'^gen/py2cs\.py$', ('fn', r'^(ref_type|data_ref)$'), 'K5'),
        (r'^gen/py2cs\.py$', None, 'CORE'),
        (r'^gen/mk_overlay\.py$', None, 'K8'),
        (r'^gen/generate\w*\.sh$', None, 'K11'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 1, 92), 'K1'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 93, 99), 'K6'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 100, 171), 'K3'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 172, 189), 'K2'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 190, 328), 'K5'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 329, 353), 'K10'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 354, 489), 'K3'),
        (r'^src/Runtime/Runtime\.cs$', ('lines', 490, 9999), 'K4'),   # SharedItems, SafeMemo1/2
        (r'^src/Runtime/Util\.cs$', ('fn', r'^(ReadF64|ReadI64|WriteF64)$'), 'K5'),
        (r'^src/Runtime/Util\.cs$', ('fn', r'^(PyHex|ParseHex|R|RunBigStack)$'), 'K7'),
        (r'^src/Runtime/Util\.cs$', None, 'MEAS'),
        (r'^src/Pilot/Dv01Task\.cs$', ('fn', r'^Rerun$'), 'K9'),
        (r'^src/Pilot/Dv01Task\.cs$', ('fn', r'^Count$'), 'MEAS'),
        (r'^src/Pilot/Explain\.cs$', None, 'K10'),
        (r'^src/(Directory\.Build\.props|Pilot/Pilot\.csproj)$', None, 'K11'),
        (r'^src/', None, 'K7'),
        (r'^models/dv01_c1\.overlay\.py$', None, 'K8'),
        (r'^models/.*\.spec\.json$', None, 'K7'),
        (r'^models/', None, 'K1'),
        (r'^(run\.sh|env\.sh|global\.json|src/Directory\.Build\.props|src/Pilot/Pilot\.csproj)$', None, 'K11'),
        (r'^gen/', None, 'MEAS'),
    ],
    'codon': [
        (r'^tools/gen_model\.py$', ('fn', r'^(memo_type|small_arg|cheap_cells|param_deps|hoisted_cells)$'), 'K3'),
        (r'^tools/gen_model\.py$', ('fn', r'^(find_policy_arrays|layout|space_order)$'), 'K2'),
        (r'^tools/gen_model\.py$', ('fn', r'^(visit_Raise)$'), 'K6'),
        (r'^tools/gen_model\.py$', ('fn', r'^(load_model)$'), 'K5'),
        (r'^tools/gen_model\.py$', None, 'CORE'),
        (r'^tools/extract_model\.py$', None, 'K1'),
        (r'^tools/gen_calls\.py$', None, 'K7'),
        (r'^src/mrt\.codon$', None, 'K5'),
        (r'^src/pio\.codon$', ('fn', r'^(_open|file_size|read_f64|read_i64|read_u8|read_text|load_json)$'), 'K5'),
        (r'^src/pio\.codon$', ('fn', r'^(peak_rss_mb|loadavg|ncores|now|rss_now_mb)$'), 'MEAS'),
        (r'^src/pio\.codon$', None, 'K7'),
        (r'^src/explain_driver\.codon$', None, 'K10'),
        (r'^src/', None, 'K7'),
        (r'^model/dv01_C1/', None, 'K8'),
        (r'^(run\.sh|tools/(build_dv01|build_series|build_unseen|prepare_unseen)\.sh)$', None, 'K11'),
        (r'^tools/', None, 'MEAS'),
    ],
    'mojo': [
        (r'^gen/gen\.py$', ('fn', r'^(memo_dims|plain_cells|call_graph|c_of)$'), 'K3'),
        (r'^gen/gen\.py$', ('fn', r'^(apply_overlay)$'), 'K8'),
        (r'^gen/gen\.py$', ('fn', r'^(ref_type|data_kind|data_elem|is_data_call)$'), 'K5'),
        (r'^gen/gen\.py$', None, 'CORE'),
        (r'^gen/gen_driver\.py$', None, 'K7'),
        (r'^tools/spec_from_results\.py$', None, 'K7'),
        (r'^src/tuned/mrt\.mojo$', ('fn', r'^expand_rows$'), 'K5'),
        (r'^src/tuned/mrt\.mojo$', ('lines', 1, 73), 'K1'),
        (r'^src/tuned/mrt\.mojo$', None, 'K3'),
        (r'^src/first/', None, 'FIRST'),
        (r'^src/direct\.mojo$', None, 'K1'),
        (r'^src/pio\.mojo$', ('fn', r'^(memcpy|read_f64|read_i64|read_u8|get|has|i|ints|f|to_f64|list_has)$'), 'K5'),
        (r'^src/pio\.mojo$', ('fn', r'^(now_s|maxrss_kb|peak_rss_mb)$'), 'MEAS'),
        (r'^src/pio\.mojo$', None, 'K7'),
        (r'^src/dv01\.mojo$', ('fn', r'^explain$'), 'K10'),
        (r'^src/', None, 'K7'),
        (r'^tools/prep\.py$', ('fn', r'^asset$'), 'B'),
        (r'^tools/prep\.py$', None, 'K5'),
        (r'^tools/timing\.py$', None, 'MEAS'),
        (r'^tools/solve_json\.py$', None, 'K7'),
        (r'^model/c1/', None, 'K8'),
        (r'^model/[^/]+/spec\.json$', None, 'K7'),
        (r'^(model/|gen/[^/]+\.json$)', None, 'K1'),
        (r'^(run\.sh|build\.sh|tools/(model_build|save_generated)\.sh)$', None, 'K11'),
        (r'^tools/', None, 'MEAS'),
    ],
    'incumbent': [
        (r'^asset/', None, 'B'),
        (r'^src/build\.py$', None, 'K11'),
        (r'^src/sec_build\.py$', None, 'K11'),
        (r'^src/pgo\.py$', None, 'K11'),
        (r'^src/gather_gen\.py$', None, 'K7'),
        (r'^src/model_edits\.py$', None, 'K8'),
        (r'^src/explain\.py$', None, 'K10'),
        (r'^src/(run_dv01|tuned)\.py$', ('fn', r'^rerun$'), 'K9'),
        (r'^src/run_dv01\.py$', ('fn', r'^(cell_evaluations|item_counts|peak_rss_mb|timing)$'), 'MEAS'),
        (r'^src/myga\.py$', ('fn', r'^(cell_evaluations)$'), 'MEAS'),
        (r'^src/sec_run\.py$', ('fn', r'^(rss_mb|cpu|peak_rss_mb)$'), 'MEAS'),
        (r'^src/', None, 'K7'),
        (r'^run\.sh$', None, 'K11'),
        (r'^tools/count_', None, 'TESTS'),
        (r'^tools/', None, 'MEAS'),
    ],
}

KEEP = {'translator', 'runtime', 'drivers', 'build', 'model_hw', 'model_cfg_gen', 'tests'}


def allocate(p):
    ref = os.environ.get('PILOT_REF') or f'origin/pilot/{p}'   # e.g. PILOT_REF=origin/eval/harmonised
    prefix = f'pilot/{p}/'
    out = defaultdict(lambda: defaultdict(int))     # cap -> file -> lines
    for full in CL.ls_tree(CL.TOOLKIT, ref, prefix):
        rel = full[len(prefix):]
        cat = 'UNMATCHED'
        for rx, c in CL.MANIFEST[p]:
            if re.search(rx, rel):
                cat = c
                break
        if cat == 'SPLIT_CELLS':
            cat = 'translator'
        if cat not in KEEP:
            continue
        lang = CL.lang_of(rel)
        text = CL.show(CL.TOOLKIT, ref, full)
        code = CL.code_lines(text, lang)
        rules = [(sel, cap) for rx, sel, cap in R[p] if re.search(rx, rel)]
        if not rules:
            raise SystemExit(f'{p}: no rule for {rel}')
        funcs = CL.functions(text, lang, code)
        for ln in sorted(code):
            cap = None
            for sel, c in rules:
                if sel is None:
                    continue
                if sel[0] == 'lines' and sel[1] <= ln <= sel[2]:
                    cap = c
                    break
            if cap is None:
                for sel, c in rules:
                    if sel is not None and sel[0] == 'fn':
                        if any(re.search(sel[1], name) and a <= ln <= b for name, a, b, n, br in funcs):
                            cap = c
                            break
            if cap is None:
                cap = next(c for sel, c in rules if sel is None)
            out[cap][rel] += 1
    return out


def main():
    res = {}
    for p in ['julia', 'rust', 'dotnet', 'codon', 'mojo', 'incumbent']:
        a = allocate(p)
        res[p] = {c: dict(v) for c, v in a.items()}
    (HERE / 'capabilities.json').write_text(json.dumps(res, indent=1))
    plats = list(res)
    print('| capability | ' + ' | '.join(plats) + ' |')
    print('|---|' + '---|' * len(plats))
    for c in ORDER:
        row = []
        for p in plats:
            v = res[p].get(c, {})
            row.append(f'{sum(v.values())} ({len(v)})' if v else '-')
        print(f'| {c} | ' + ' | '.join(row) + ' |')
    for p in plats:
        print(f'\n## {p}')
        for c in ORDER:
            if c in res[p]:
                print(f'  {c}: ' + ', '.join(f'{f} {n}' for f, n in sorted(res[p][c].items(), key=lambda x: -x[1])))


if __name__ == '__main__':
    main()
