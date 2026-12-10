"""Markdown tables of results/cloud (the cloud runs of cloud_runs.sh), for REPORT.md."""
import glob
import json
import os
import re

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results', 'cloud')
J = lambda n: json.load(open(os.path.join(R, n)))
M, PR = ('myga', 'ulsg', 'va'), ('f64', 'f32', 'mixed')

print('### Loop form (cloud CPU, 4 cores; timing book; best of 3 after a warm-up)\n')
print('| model | precision | build s (generate + compile + link) | shipped check (1 worker) | timing check (4 workers) | 1 worker s | 4 workers s | policies/s (4) |')
print('|---|---|---|---|---|---|---|---|')
for m in M:
    for p in PR:
        b = J(f'loop-build_{m}_{p}.json')
        r1, r4 = J(f'loop-run_{m}_timing_1_{p}.json'), J(f'loop-run_{m}_timing_4_{p}.json')
        def chk(f):
            t = open(os.path.join(R, f)).read()
            ln = next((l for l in t.splitlines() if '.bin:' in l), '')
            a = re.search(r'(\d+) of (\d+) within tolerance.*?(\d+) bit-equal', ln)
            return ('PASS' if t.strip().endswith('PASS') else 'FAIL (f64 tolerance; see the precision tests)' if '_f64_' not in f else 'FAIL') + (f', {a.group(3)}/{a.group(2)} bit-eq' if a else '')
        print(f'| {m} | {p} | {b["generate_s"]:.2f} + {b["compile_s"]:.1f} + {b["link_s"]:.2f} | {chk(f"check_loop_{m}_{p}_shipped.txt")} '
              f'| {chk(f"check_loop_{m}_{p}_timing4.txt")} | {r1["best_s"]:.3f} | {r4["best_s"]:.3f} '
              f'| {r4["policies_per_s"]:,.0f} |')
print('\n### GPU form checked without a GPU (`gpu-check-cpu`)\n')
print('| model | precision | NVRTC -> PTX | sm_86 cubin: registers, stack, spills | shipped (CPU run, GPU order) | timing (CPU run, GPU order) | precision test |')
print('|---|---|---|---|---|---|---|')
for m in M:
    for p in PR:
        d = J(f'gpu-check-cpu_{m}_{p}.json')
        c = {x['what'].split(':')[0].split(',')[0]: x for x in d['checks']}
        ptx = next(x for x in d['checks'] if x['what'].startswith('NVRTC'))
        cub = next((x for x in d['checks'] if x['what'].startswith('nvJitLink')), None)
        sh = next(x for x in d['checks'] if 'shipped book' in x['what'])
        tm = next(x for x in d['checks'] if 'timing book' in x['what'])
        pt = next((x for x in d['checks'] if x['what'].startswith('precision')), None)
        m_used = re.findall(r'info    : used (\d+) registers.*?(\d+) stack', cub['detail']) if cub else []
        spill = re.findall(r'(\d+) bytes spill stores', cub['detail']) if cub else []
        regs = f'{m_used[0][0]} regs, {m_used[0][1]} B stack, {max(map(int, spill)) if spill else 0} B spill' if m_used else (cub or {}).get('detail', '')[:60]
        def res(x):
            bits = re.search(r'(\d+) of (\d+) within tolerance.*?(\d+) bit-equal', x['detail'])
            rel = re.search(r'largest relative difference ([0-9.e+-]+)', x['detail'])
            s = f'{bits.group(1)}/{bits.group(2)} in tol, {bits.group(3)} bit-eq' if bits else ''
            return ('PASS ' if x['ok'] else ('FAIL ' if x['ok'] is False else '')) + s + (f'; max rel {rel.group(1)}' if rel else '')
        ptxs = re.search(r'(\d+) bytes of PTX in ([0-9.]+) s', ptx['detail'])
        print(f'| {m} | {p} | {"ok" if ptx["ok"] else "FAIL"} ({int(ptxs.group(1))//1024} KB, {ptxs.group(2)} s) | {regs} | {res(sh)} | {res(tm)} '
              f'| {(pt["detail"].split(" / ")[-1] if pt else "(reference)")} |')
print('\n### Precision tests (against this back end\'s own f64)\n')
print('| model | form | variant | (i) monthly totals | (ii) cash-flow sums | (iii) state per policy | (iv) discrete | result |')
print('|---|---|---|---|---|---|---|---|')
def ptest(lines):
    g = lambda k: next((l for l in lines if l.startswith(k)), '')
    w = lambda l: (re.search(r'(PASS|FAIL)\s+worst[^0-9]*([0-9.e+-]+)', l) or re.search(r'(PASS|FAIL)', l))
    out = []
    for k in ('(i) monthly totals, timing', '(ii) cash-flow sums, timing', '(iii) state', '(iv) discrete'):
        mm = w(g(k))
        out.append(f'{mm.group(1)} {mm.group(2) if mm and mm.lastindex and mm.lastindex > 1 else ""}' if mm else '?')
    return out + [lines[-1].split(':')[-1].strip() if lines else '?']
for m in M:
    for p in ('f32', 'mixed'):
        lines = open(os.path.join(R, f'precision_loop_{m}_{p}.txt')).read().strip().splitlines()
        print(f'| {m} | loop | {p} | ' + ' | '.join(ptest(lines)) + ' |')
        d = J(f'gpu-check-cpu_{m}_{p}.json')
        pt = next((x for x in d['checks'] if x['what'].startswith('precision')), None)
        print(f'| {m} | GPU (CPU run) | {p} | ' + ' | '.join(ptest(pt['detail'].split(' / '))) + ' |')
