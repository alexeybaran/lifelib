#!/usr/bin/env python3
"""Line counts for the pilot code review (read-only; reads git objects, never a work tree).

Counting rule: a line counts when it is not blank and is not only a comment.  Comments are
  - Python, Cython, Codon, Mojo: '#' comments and docstrings (a string literal that is a whole
    statement), found with Python's tokenizer (fallback: '#' lines and triple-quoted blocks);
  - Julia: '#' lines, '#= ... =#' blocks, and string literals standing alone on their lines
    (docstrings, including triple-quoted ones);
  - Rust, C#: '//' lines and '/* ... */' blocks;
  - shell, TOML: '#' lines; JSON: every non-blank line counts; XML: '<!-- -->' lines excluded.
A line holding code and a trailing comment counts.

Usage: python3 count_lines.py [--json OUT.json]
Writes a markdown summary to stdout.  Sources:
  - /home/user/modelx-benchmark-toolkit, refs origin/pilot/<platform> (pilot/<platform>/ subtree)
  - /home/user/modelx-cython at 3d1d955 (the commit the incumbent pins) and at
    origin/claude/lifelib-asset-alm-library-s3l80l
  - /home/user/lifelib at e31f07f (the commit the incumbent pins): the model sources it compiles.
"""
import io
import json
import os
import re
import subprocess
import sys
import tokenize
from collections import defaultdict

TOOLKIT = '/home/user/modelx-benchmark-toolkit'
MXCY = '/home/user/modelx-cython'
LIFELIB = '/home/user/lifelib'
MODELX = '/home/user/modelx'

# ------------------------------------------------------------------ git access (read only)

def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, check=True).stdout


def ls_tree(repo, rev, prefix=''):
    out = git(repo, 'ls-tree', '-r', '--name-only', rev, '--', prefix) if prefix else \
        git(repo, 'ls-tree', '-r', '--name-only', rev)
    return [l for l in out.decode().splitlines() if l]


def show(repo, rev, path):
    return git(repo, 'show', f'{rev}:{path}').decode('utf-8', 'replace')

# ------------------------------------------------------------------ languages

LANG = {
    '.py': 'Python', '.pyx': 'Cython', '.pxd': 'Cython', '.jl': 'Julia', '.rs': 'Rust',
    '.cs': 'C#', '.codon': 'Codon', '.mojo': 'Mojo', '.sh': 'shell', '.json': 'JSON',
    '.toml': 'TOML', '.props': 'XML', '.csproj': 'XML', '.lock': 'lock',
}


def lang_of(path):
    for ext, l in LANG.items():
        if path.endswith(ext):
            return l
    if path.endswith('run.sh') or path.endswith('.sh'):
        return 'shell'
    return 'other'


def code_lines_python(text):
    """Set of 1-based line numbers holding code (tokenizer based)."""
    lines = set()
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return None
    skip = {tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT,
            tokenize.ENDMARKER}
    # group tokens into logical lines to find docstring statements
    logical, cur = [], []
    for t in toks:
        cur.append(t)
        if t.type in (tokenize.NEWLINE, tokenize.ENDMARKER):
            logical.append(cur)
            cur = []
    if cur:
        logical.append(cur)
    for lt in logical:
        sig = [t for t in lt if t.type not in skip]
        if not sig:
            continue
        if all(t.type == tokenize.STRING for t in sig):
            continue      # a docstring or a bare string statement
        for t in sig:
            for ln in range(t.start[0], t.end[0] + 1):
                lines.add(ln)
    return lines


def code_lines_generic(text, lang):
    out = set()
    in_block = False
    in_triple = False
    for i, raw in enumerate(text.split('\n'), 1):
        s = raw.strip()
        if lang in ('Python', 'Cython', 'Codon', 'Mojo'):
            if in_triple:
                if s.count('"""') % 2 == 1 or s.count("'''") % 2 == 1:
                    in_triple = False
                continue
            if not s or s.startswith('#'):
                continue
            if (s.startswith('"""') or s.startswith("'''")) and (s.count('"""') + s.count("'''")) == 1:
                in_triple = True
                continue
            if (s.startswith('"""') and s.endswith('"""') and len(s) >= 6):
                continue
            out.add(i)
        elif lang == 'Julia':
            if in_block:
                if '=#' in s:
                    in_block = False
                continue
            if in_triple:
                if '"""' in s:
                    in_triple = False
                continue
            if not s or s.startswith('#'):
                if s.startswith('#='):
                    in_block = '=#' not in s[2:]
                continue
            if s.startswith('"""'):
                if s.count('"""') == 1:
                    in_triple = True
                continue
            if re.fullmatch(r'"(?:[^"\\]|\\.)*"', s):
                continue      # one-line docstring
            out.add(i)
        elif lang in ('Rust', 'C#'):
            if in_block:
                if '*/' in s:
                    in_block = False
                continue
            if not s or s.startswith('//'):
                continue
            if s.startswith('/*'):
                in_block = '*/' not in s
                continue
            out.add(i)
        elif lang in ('shell', 'TOML'):
            if not s or (s.startswith('#') and not s.startswith('#!')) or s.startswith('#!'):
                continue
            out.add(i)
        elif lang == 'XML':
            if not s or s.startswith('<!--'):
                continue
            out.add(i)
        else:   # JSON, lock, other
            if s:
                out.add(i)
    return out


def code_lines(text, lang):
    if lang in ('Python', 'Cython', 'Codon', 'Mojo'):
        r = code_lines_python(text)
        if r is not None:
            return r
    return code_lines_generic(text, lang)

# ------------------------------------------------------------------ functions and branches

BRANCH = {
    'py': re.compile(r'\b(if|elif|for|while|except|and|or|case)\b'),
    'jl': re.compile(r'\b(if|elseif|for|while|catch)\b|&&|\|\||\s\?\s'),
    'rs': re.compile(r'\b(if|for|while|loop|match)\b|&&|\|\||=>'),
    'cs': re.compile(r'\b(if|for|foreach|while|case|catch)\b|&&|\|\||\s\?\s'),
}
STRIP_STR = re.compile(r'"(?:[^"\\\n]|\\.)*"|\'(?:[^\'\\\n]|\\.)*\'')


def functions(text, lang, codeset):
    """[(name, first_line, last_line, code_lines, branches)] for the file's functions."""
    lines = text.split('\n')
    res = []
    if lang in ('Python', 'Cython', 'Codon', 'Mojo'):
        pat = re.compile(r'^(\s*)(?:async\s+)?(?:@\w+\s+)?(?:def|fn|cpdef|cdef\s+(?:inline\s+)?[\w\[\], ]*?)\s+(\w+)\s*[\[(]')
        kind = 'py'
        for i, l in enumerate(lines):
            m = pat.match(l)
            if not m or l.strip().startswith('cdef class'):
                continue
            ind = len(m.group(1).expandtabs())
            j = i + 1
            # skip the rest of a multi-line signature
            while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > ind or lines[j].strip().startswith(')')):
                j += 1
            res.append((m.group(2), i + 1, j, kind))
    elif lang == 'Julia':
        pat = re.compile(r'^(\s*)(?:@\w+\s+)*(function|macro)\s+([\w.!]+)')
        kind = 'jl'
        for i, l in enumerate(lines):
            m = pat.match(l)
            if not m or re.search(r'\bend\s*\)?\s*$', l):
                continue      # no match, or a one-line definition
            ind = len(m.group(1))
            j = i + 1
            while j < len(lines):
                s = lines[j]
                if s.strip() == 'end' and len(s) - len(s.lstrip()) == ind:
                    break
                j += 1
            res.append((m.group(3), i + 1, j + 1, kind))
    elif lang in ('Rust', 'C#'):
        if lang == 'Rust':
            pat = re.compile(r'^\s*(?:pub(?:\([^)]*\))?\s+)?(?:const\s+|unsafe\s+|extern\s+"C"\s+)*fn\s+(\w+)')
            kind = 'rs'
        else:
            pat = re.compile(r'^\s*(?:(?:public|private|internal|protected|static|override|readonly|unsafe|sealed|virtual|async|extern|new)\s+)+[\w<>\[\],.?() ]*?\b(\w+)\s*(?:<[^>]*>)?\s*\((?!.*;\s*$)')
            kind = 'cs'
        for i, l in enumerate(lines):
            m = pat.match(l)
            if not m:
                continue
            if lang == 'C#' and re.match(r'^\s*(?:public|private|internal|protected|static|readonly|sealed|abstract)?\s*(?:static\s+)?(?:sealed\s+)?(?:class|struct|record|enum|interface)\b', l):
                continue
            if lang == 'C#' and '=>' in l and '{' not in l:
                continue      # expression-bodied member
            depth, started, j = 0, False, i
            while j < len(lines):
                t = STRIP_STR.sub('""', lines[j])
                t = t.split('//')[0]
                depth += t.count('{') - t.count('}')
                if '{' in t:
                    started = True
                if started and depth <= 0:
                    break
                if not started and t.rstrip().endswith(';'):
                    break
                j += 1
            if started:
                res.append((m.group(1), i + 1, j + 1, kind))
    out = []
    for name, a, b, kind in res:
        body = [ln for ln in range(a, b + 1) if ln in codeset]
        br = sum(len(BRANCH[kind].findall(STRIP_STR.sub('""', lines[ln - 1]).split('#')[0] if kind in ('py', 'jl') else STRIP_STR.sub('""', lines[ln - 1]))) for ln in body)
        out.append((name, a, b, len(body), br))
    return out

# ------------------------------------------------------------------ manifests

# category keys
CATS = ['model_src', 'model_cfg_gen', 'model_hw', 'asset', 'translator', 'runtime', 'drivers', 'build', 'tests']
CAT_NAMES = {
    'model_src': 'model source kept in the repo, produced once from formulas.json (or used as is)',
    'model_cfg_gen': 'per-model driver specs produced by a script from results.json (not hand-written)',
    'model_hw': 'model overlays and per-model configuration written by hand',
    'asset': 'task B asset step (direct-style model code, hand-written)',
    'translator': 'translator / generator / macros',
    'runtime': 'runtime library',
    'drivers': 'drivers and glue (report drivers, entry points, explain)',
    'build': 'build, run and measurement scripts, manifests',
    'tests': 'tests and check tools',
}

# (regex on the path relative to pilot/<platform>/, category); first match wins; None = excluded
MANIFEST = {
    'julia': [
        (r'^(results|generated)/', None), (r'\.md$', None), (r'^Manifest\.toml$', None), (r'\.gitignore$', None),
        (r'^model/dv01_c1\.jl$', 'model_src'),
        (r'^model/[a-z0-9_]+\.jl$', 'model_src'),
        (r'^model/.*\.config\.json$', 'model_hw'),
        (r'^tools/py2jl\.py$', 'translator'),
        (r'^src/(first/)?Cells\.jl$', 'SPLIT_CELLS'),
        (r'^src/(ModelIO|Common)\.jl$', 'runtime'),
        (r'^src/asset_(first|tuned)\.jl$', 'asset'),
        (r'^src/(cellcheck|build_check)\.jl$', 'tests'),
        (r'^src/', 'drivers'),
        (r'^Pilot\w+/src/', 'drivers'),
        (r'^(run\.sh|tools/|Project\.toml|Pilot\w+/Project\.toml)', 'build'),
    ],
    'incumbent': [
        (r'^(results|generated)/', None), (r'\.md$', None), (r'\.gitignore$', None),
        (r'^src/model_edits\.py$', 'model_hw'),
        (r'^src/(build|sec_build|gather_gen|pgo)\.py$', 'translator'),
        (r'^asset/asset_step\.pyx$', 'asset'),
        (r'^tools/count_(cells|myga)\.py$', 'tests'),
        (r'^src/', 'drivers'),
        (r'^asset/run_asset', 'drivers'),
        (r'^(run\.sh|asset/setup_asset\.py|tools/)', 'build'),
    ],
    'rust': [
        (r'^(results|gen)/', None), (r'\.md$', None), (r'\.gitignore$', None), (r'Cargo\.lock$', None),
        (r'^(models|tools/rehearsal_rh_myga)/[^/]+/(refs|data|types)\.json$', None),
        (r'^tools/rehearsal_rh_myga/', None),      # rehearsal model, not built
        (r'^models/dv01_c1/', 'model_hw'),
        (r'^models/[^/]+/model\.json$', 'model_hw'),
        (r'^models/[^/]+/\w+\.py$', 'model_src'),
        (r'^tools/(gen\.py|import_model\.py|generate_all\.sh|port_unseen\.sh)$', 'translator'),
        (r'^rt/src/', 'runtime'),
        (r'^src/asset(_tuned)?\.rs$', 'asset'),
        (r'^src/', 'drivers'),
        (r'^(run\.sh|Cargo\.toml|rt/Cargo\.toml|rust-toolchain\.toml|tools/)', 'build'),
    ],
    'dotnet': [
        (r'^(results|results_final\.log)', None), (r'\.md$', None), (r'\.gitignore$', None),
        (r'\.g\.cs$', None), (r'packages\.lock\.json$', None),
        (r'^models/dv01_c1\.overlay\.json$', None),     # generated by mk_overlay.py from the .py
        (r'^models/.*\.spec\.json$', 'model_cfg_gen'),   # written from results.json by a script not committed
        (r'^models/', 'model_hw'),
        (r'^gen/(py2cs|mk_overlay)\.py$', 'translator'),
        (r'^gen/generate\w*\.sh$', 'translator'),
        (r'^src/Runtime/', 'runtime'),
        (r'^src/Pilot/Asset(Tuned)?\.cs$', 'asset'),
        (r'^src/(Pilot|Models)/.*\.cs$', 'drivers'),
        (r'^(run\.sh|env\.sh|global\.json|src/Directory\.Build\.props|src/Pilot/Pilot\.csproj|gen/)', 'build'),
    ],
    'codon': [
        (r'^(results|generated)/', None), (r'\.md$', None), (r'\.gitignore$', None),
        (r'^model/dv01_C1/', 'model_hw'),
        (r'^model/', 'model_src'),
        (r'^tools/(extract_model|gen_model|gen_calls)\.py$', 'translator'),
        (r'^src/(pio|mrt)\.codon$', 'runtime'),
        (r'^src/asset(_tuned)?\.codon$', 'asset'),
        (r'^src/', 'drivers'),
        (r'^(run\.sh|tools/)', 'build'),
    ],
    'mojo': [
        (r'^(results|generated)/', None), (r'\.md$', None), (r'\.gitignore$', None), (r'requirements\.lock$', None),
        (r'^model/[^/]+/spec\.json$', 'model_cfg_gen'),  # generated by tools/spec_from_results.py
        (r'^model/', 'model_hw'),
        (r'^gen/[^/]+\.json$', 'model_hw'),
        (r'^gen/(gen|gen_driver)\.py$', 'translator'),
        (r'^tools/spec_from_results\.py$', 'translator'),
        (r'^src/(first/|tuned/)?mrt\.mojo$', 'runtime'),
        (r'^src/pio\.mojo$', 'runtime'),
        (r'^src/direct\.mojo$', 'runtime'),
        (r'^src/asset(_tuned)?\.mojo$', 'asset'),
        (r'^src/', 'drivers'),
        (r'^tools/(prep|timing|solve_json)\.py$', 'drivers'),
        (r'^(run\.sh|build\.sh|tools/)', 'build'),
    ],
}

# Julia Cells.jl: the macros (and their compile-time analyses) versus the run-time caches and helpers.
# Split by a marker: lines from 'function space_item end' to the trace section and from the macros
# marker to the end are macro machinery; the rest is runtime.  Located by regex in each file.


def split_cells(text):
    lines = text.split('\n')
    n = len(lines)
    def find(rx, default):
        for i, l in enumerate(lines):
            if re.search(rx, l):
                return i + 1
        return default
    a = find(r'^function space_item end', n + 1)
    b = find(r'^# -+ tracing', a)
    c = find(r'^# -+ the macros', n + 1)
    macro = set(range(a, b)) | set(range(c, n + 1))
    return macro      # 1-based line numbers counted as 'translator'

# per-model generated outputs: (platform, model, regex) - lines are code lines as above
GENERATED = {
    'julia': [('dv01 (macro input, py2jl output)', r'^model/dv01\.jl$'), ('myga', r'^model/myga\.jl$'),
              ('ulsg', r'^model/unseen\.jl$'), ('va', r'^model/va\.jl$'),
              ('dv01 tuned, macro-expanded', r'^generated/dv01\.tuned\.expanded\.jl$'),
              ('myga tuned, macro-expanded', r'^generated/myga\.tuned\.expanded\.jl$'),
              ('ulsg tuned, macro-expanded', r'^generated/unseen\.tuned\.expanded\.jl$'),
              ('va tuned, macro-expanded', r'^generated/va\.tuned\.expanded\.jl$')],
    'rust': [('dv01 tuned', r'^gen/gen_dv01_tuned/src/lib\.rs$'), ('dv01 first', r'^gen/gen_dv01_first/src/lib\.rs$'),
             ('myga', r'^gen/gen_myga_tuned/src/lib\.rs$'), ('ulsg', r'^gen/gen_ulsg_tuned/src/lib\.rs$'),
             ('va', r'^gen/gen_va_tuned/src/lib\.rs$')],
    'dotnet': [('dv01 tuned', r'Dv01Tuned\.g\.cs$'), ('dv01 first', r'Dv01First\.g\.cs$'),
               ('myga', r'MygaTuned\.g\.cs$'), ('ulsg', r'UnseenTuned\.g\.cs$'), ('va', r'VaTuned\.g\.cs$')],
    'codon': [('dv01 tuned', r'^generated/tuned/model_tuned\.codon$'), ('dv01 first', r'^generated/first/model_first\.codon$'),
              ('myga', r'^generated/myga/model_myga\.codon$'), ('ulsg', r'^generated/ulsg/model_ulsg\.codon$'),
              ('va', r'^generated/va/model_va\.codon$')],
    'mojo': [('dv01 tuned', r'^generated/tuned/model\.mojo$'), ('dv01 first', r'^generated/first/model\.mojo$'),
             ('myga', r'^generated/myga/model\.mojo$'), ('myga driver', r'^generated/myga/driver\.mojo$'),
             ('ulsg', r'^generated/unseen_tuned/model\.mojo$'),
             ('va', r'^generated/va/model\.mojo$'), ('va driver', r'^generated/va/driver\.mojo$')],
    'incumbent': [('dv01 tuned, exported model', r'^generated/base_tuned/model/.*\.py$'),
                  ('dv01 tuned, mx2cy classes', r'^generated/base_tuned/model_cy/.*\.(py|pyx|pxd)$'),
                  ('myga, mx2cy classes', r'^generated/myga/MYGA_US_SEC_nomx_cy/.*\.(py|pyx|pxd)$'),
                  ('ulsg, mx2cy classes', r'^generated/unseen/.*_nomx_cy/.*\.(py|pyx|pxd)$'),
                  ('va, mx2cy classes', r'^generated/va/.*_nomx_cy/.*\.(py|pyx|pxd)$'),
                  ('myga gather (gather_gen.py)', r'^generated/myga/sec_gather\.pyx$'),
                  ('va gather (gather_gen.py)', r'^generated/va/sec_gather\.pyx$')],
}

# identifiers that tie machinery to these models (counted in translator, runtime and driver files)
MODEL_NAMES = re.compile(
    r'\b(Valuation|Market|Actual|Projection|av_pp|proj_len|liability_pv|net_cf|P_t_T_path|ESG|'
    r'shock_bp|cashflow_at_offset|book_projection_end|remaining_months|sa_pp|subaccount\w*|'
    r'policy_count|myga|MYGA|ulsg|ULSG|unseen|va|VA|dv01|DV01|idx|scen_id|valuation_month|'
    r'as_of_month|shock|act|t_entry|is_active)\b')

# ------------------------------------------------------------------ main

def count_platform(p):
    ref = os.environ.get('PILOT_REF') or f'origin/pilot/{p}'   # e.g. PILOT_REF=origin/eval/harmonised
    prefix = f'pilot/{p}/'
    paths = ls_tree(TOOLKIT, ref, prefix)
    cats = defaultdict(int)
    files = defaultdict(list)
    langs = defaultdict(lambda: defaultdict(int))
    funcs = []
    special = []
    gen = defaultdict(lambda: [0, 0])
    for full in paths:
        rel = full[len(prefix):]
        lang = lang_of(rel)
        # generated per model
        for label, rx in GENERATED.get(p, []):
            if re.search(rx, rel):
                text = show(TOOLKIT, ref, full)
                cl = code_lines(text, lang)
                gen[label][0] += len(cl)
                gen[label][1] += 1
        cat = 'UNMATCHED'
        for rx, c in MANIFEST[p]:
            if re.search(rx, rel):
                cat = c
                break
        if cat is None or lang in ('other',) and not rel.endswith('run.sh'):
            continue
        if cat == 'UNMATCHED':
            if re.search(r'\.(bin|txt|log|csv|xz|c)$', rel):
                continue
            cat = 'build'
        text = show(TOOLKIT, ref, full)
        cl = code_lines(text, lang)
        if cat == 'SPLIT_CELLS':
            mac = split_cells(text)
            n_mac = len(cl & mac)
            n_rt = len(cl - mac)
            cats['translator'] += n_mac
            cats['runtime'] += n_rt
            files['translator'].append((rel + ' (macros)', n_mac, lang))
            files['runtime'].append((rel + ' (caches, helpers)', n_rt, lang))
            langs['translator'][lang] += n_mac
            langs['runtime'][lang] += n_rt
            catset = ('translator',)
        else:
            cats[cat] += len(cl)
            files[cat].append((rel, len(cl), lang))
            langs[cat][lang] += len(cl)
            catset = (cat,)
        if any(c in ('translator', 'runtime', 'drivers') for c in catset) or cat == 'SPLIT_CELLS':
            for name, a, b, n, br in functions(text, lang, cl):
                funcs.append((n, br, rel, name, a, b))
            for i, l in enumerate(text.split('\n'), 1):
                if i in cl:
                    hits = sorted(set(MODEL_NAMES.findall(STRIP_STR.sub(lambda m: m.group(0), l))))
                    if hits:
                        special.append((rel, i, hits, l.strip()[:160]))
        if cat in ('asset',):
            for name, a, b, n, br in functions(text, lang, cl):
                funcs.append((n, br, rel + ' [task B]', name, a, b))
    return dict(cats=dict(cats), files={k: sorted(v) for k, v in files.items()},
                langs={k: dict(v) for k, v in langs.items()},
                funcs=sorted(funcs, reverse=True), special=special,
                generated={k: v for k, v in gen.items()}, nfiles={k: len(v) for k, v in files.items()})


def count_repo(repo, rev, rx_keep, rx_drop=None):
    paths = [p for p in ls_tree(repo, rev) if re.search(rx_keep, p) and not (rx_drop and re.search(rx_drop, p))]
    tot, by = 0, defaultdict(int)
    funcs = []
    per = []
    for path in paths:
        lang = lang_of(path)
        text = show(repo, rev, path)
        cl = code_lines(text, lang)
        tot += len(cl)
        by[lang] += len(cl)
        per.append((path, len(cl)))
        for name, a, b, n, br in functions(text, lang, cl):
            funcs.append((n, br, path, name, a, b))
    return dict(total=tot, by_lang=dict(by), nfiles=len(paths), files=sorted(per, key=lambda x: -x[1]),
                funcs=sorted(funcs, reverse=True))


def main():
    out_json = None
    if '--json' in sys.argv:
        out_json = sys.argv[sys.argv.index('--json') + 1]
    res = {}
    for p in ['julia', 'incumbent', 'rust', 'dotnet', 'codon', 'mojo']:
        res[p] = count_platform(p)
    # the incumbent's owned machinery and model sources
    res['_mxcy_pinned'] = count_repo(MXCY, '3d1d955', r'^modelx_cython/.*\.(py|pyx|pxd)$', r'/tests/')
    res['_mxcy_pinned_tests'] = count_repo(MXCY, '3d1d955', r'^modelx_cython/tests/.*\.py$')
    res['_mxcy_tip'] = count_repo(MXCY, 'origin/claude/lifelib-asset-alm-library-s3l80l',
                                  r'^modelx_cython/.*\.(py|pyx|pxd)$', r'/tests/')
    res['_modelx_pinned'] = count_repo(MODELX, '1b82902', r'^modelx/.*\.py$', r'/tests/')
    base = 'lifelib/libraries/uslib/products/'
    res['_lifelib_models'] = {
        'dv01_sec (Spaces, report, compiled route)': count_repo(LIFELIB, 'e31f07f', base + r'fixed_deferred_annuity/dv01_sec/.*\.py$'),
        'MYGA_US_SEC': count_repo(LIFELIB, 'e31f07f', base + r'fixed_deferred_annuity/MYGA_US_SEC/.*\.py$'),
        'ULSG_US_SEC': count_repo(LIFELIB, 'e31f07f', base + r'guaranteed_ul/ULSG_US_SEC/.*\.py$'),
        'VA_US_SEC': count_repo(LIFELIB, 'e31f07f', base + r'variable_annuity/VA_US_SEC/.*\.py$'),
        'spec_sec.py + sample_sec.py (fixed_deferred_annuity)': count_repo(LIFELIB, 'e31f07f', base + r'fixed_deferred_annuity/(spec|sample)_sec\.py$'),
        'spec_sec.py + sample_sec.py (guaranteed_ul)': count_repo(LIFELIB, 'e31f07f', base + r'guaranteed_ul/(spec|sample)_sec\.py$'),
        'spec_sec.py + sample_sec.py (variable_annuity)': count_repo(LIFELIB, 'e31f07f', base + r'variable_annuity/(spec|sample)_sec\.py$'),
    }
    for v in res['_lifelib_models'].values():
        v.pop('funcs', None)
    # print summary
    print('| platform | ' + ' | '.join(CATS) + ' | machinery (translator+runtime+drivers+build) | files (hand-written) |')
    print('|---' * (len(CATS) + 3) + '|')
    for p in ['julia', 'incumbent', 'rust', 'dotnet', 'codon', 'mojo']:
        c = res[p]['cats']
        mach = sum(c.get(k, 0) for k in ('translator', 'runtime', 'drivers', 'build'))
        nf = sum(res[p]['nfiles'].values())
        print(f'| {p} | ' + ' | '.join(str(c.get(k, 0)) for k in CATS) + f' | {mach} | {nf} |')
    for k in ('_mxcy_pinned', '_mxcy_pinned_tests', '_mxcy_tip', '_modelx_pinned'):
        print(k, res[k]['total'], res[k]['by_lang'], res[k]['nfiles'], 'files')
    for k, v in res['_lifelib_models'].items():
        print('lifelib', k, v['total'], v['nfiles'], 'files')
    print()
    for p in ['julia', 'incumbent', 'rust', 'dotnet', 'codon', 'mojo']:
        print('##', p)
        print('languages:', res[p]['langs'])
        print('generated:', res[p]['generated'])
        print('largest functions (code lines, branches, file, name, lines):')
        for f in res[p]['funcs'][:12]:
            print('  ', f)
    print('## modelx-cython 3d1d955 largest functions')
    for f in res['_mxcy_pinned']['funcs'][:12]:
        print('  ', f)
    print('## modelx-cython 3d1d955 largest files')
    for f in res['_mxcy_pinned']['files'][:15]:
        print('  ', f)
    if out_json:
        with open(out_json, 'w') as fh:
            json.dump(res, fh, indent=1, default=list)


if __name__ == '__main__':
    main()
