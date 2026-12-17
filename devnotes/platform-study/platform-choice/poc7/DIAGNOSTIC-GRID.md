# Diagnostic coverage across builds

Each reported ratio uses H minimum warm seconds divided by F minimum warm seconds within the same invocation pair. Each entry links to its raw journal line. No pair is selected as representative. No diagnostic counts toward confirmation. **All 90 confirmations remain open.**

Observed slots have at least one complete checked pair. Clean slots have at least one such pair without a known launcher failure. Missing slots have no complete checked pair. The same slot can appear in several builds. The union counts it once.

| Scope | Required | Pairs | Failed pairs | Launcher flags | Observed slots | Clean slots | Missing slots |
|---|---:|---:|---:|---:|---:|---:|---:|
| Union | 90 | 94 | 0 | 2 | 61 | 61 | 29 |
| Route P | 30 | 29 | 0 | 0 | 24 | 24 | 6 |
| Route C | 30 | 43 | 0 | 0 | 24 | 24 | 6 |
| Route J | 30 | 22 | 0 | 2 | 13 | 13 | 17 |
| W1 | 36 | 57 | 0 | 1 | 33 | 33 | 3 |
| W4 | 36 | 37 | 0 | 1 | 28 | 28 | 8 |
| W8 | 18 | 0 | 0 | 0 | 0 | 0 | 18 |
| compact | 90 | 11 | 0 | 0 | 6 | 6 | 84 |
| dense | 90 | 4 | 0 | 0 | 4 | 4 | 86 |
| fast | 90 | 7 | 0 | 1 | 6 | 6 | 84 |
| interior | 90 | 2 | 0 | 0 | 2 | 2 | 88 |
| prefix | 90 | 3 | 0 | 0 | 2 | 2 | 88 |
| reuse | 90 | 2 | 0 | 1 | 2 | 1 | 88 |
| rows | 90 | 2 | 0 | 0 | 2 | 2 | 88 |
| split | 90 | 1 | 0 | 0 | 1 | 1 | 89 |
| turbo | 90 | 16 | 0 | 0 | 16 | 16 | 74 |
| wide | 90 | 46 | 0 | 0 | 46 | 46 | 44 |

## Launcher failures

See [TURBO.md](TURBO.md). The journal retains the completed worker results. A subsequent attempt never cancels a flag on the original pair.

- [reuse L2 HF 41.7% ⚠ launcher](evidence/cross-reuse/pairs.jsonl#L2) — Outer shell failed, cause unknown.
- [fast L4 HF 62.0% ⚠ launcher](evidence/cross-fast/pairs.jsonl#L4) — Wrapper parse failure after a live edit.

## All required slots

HF means control first. FH means candidate first. The default JIT is implicit. Nonzero Julia recovery counts are shown. Each slot is a workload, independent of how many variants have been tried.

| Route | Product | Revision | Mode | W | Policies | Fields | Diagnostic pairs |
|---|---|---|---|---:|---:|---:|---|
| P | myga | myga-base | recursive | 1 | 11200 | 16 | [wide L13 HF 111.2%](evidence/cross-wide/pairs.jsonl#L13) |
| P | myga | myga-transfer | recursive | 1 | 11200 | 16 | [turbo L14 HF 104.6%](evidence/cross-turbo/pairs.jsonl#L14)<br>[wide L41 HF 86.0%](evidence/cross-wide/pairs.jsonl#L41) |
| P | myga | myga-base | recursive | 4 | 11200 | 16 | [wide L29 HF 114.0%](evidence/cross-wide/pairs.jsonl#L29) |
| P | myga | myga-transfer | recursive | 4 | 11200 | 16 | [turbo L11 HF 101.9%](evidence/cross-turbo/pairs.jsonl#L11)<br>[wide L35 HF 74.7%](evidence/cross-wide/pairs.jsonl#L35) |
| P | myga | myga-base | recursive | 8 | 11200 | 16 | Missing |
| P | va | base-2 | recursive | 1 | 6647 | 20 | [wide L16 HF 106.6%](evidence/cross-wide/pairs.jsonl#L16) |
| P | va | amount2-2 | recursive | 1 | 6647 | 22 | [turbo L15 HF 137.6%](evidence/cross-turbo/pairs.jsonl#L15)<br>[wide L45 HF 94.8%](evidence/cross-wide/pairs.jsonl#L45) |
| P | va | base-2 | recursive | 4 | 6647 | 20 | [wide L33 HF 105.9%](evidence/cross-wide/pairs.jsonl#L33) |
| P | va | amount2-2 | recursive | 4 | 6647 | 22 | [turbo L13 HF 129.6%](evidence/cross-turbo/pairs.jsonl#L13)<br>[wide L39 HF 110.3%](evidence/cross-wide/pairs.jsonl#L39) |
| P | va | base-2 | recursive | 8 | 6647 | 20 | Missing |
| P | ulsg | ulsg-base | recursive | 1 | 9000 | 15 | [wide L4 HF 101.8%](evidence/cross-wide/pairs.jsonl#L4) |
| P | ulsg | S-fee | recursive | 1 | 9000 | 15 | [wide L43 HF 112.5%](evidence/cross-wide/pairs.jsonl#L43) |
| P | ulsg | ulsg-base | recursive | 4 | 9000 | 15 | [wide L31 HF 100.9%](evidence/cross-wide/pairs.jsonl#L31) |
| P | ulsg | S-fee | recursive | 4 | 9000 | 15 | [turbo L12 HF 118.8%](evidence/cross-turbo/pairs.jsonl#L12)<br>[wide L37 HF 91.8%](evidence/cross-wide/pairs.jsonl#L37) |
| P | ulsg | ulsg-base | recursive | 8 | 9000 | 15 | Missing |
| P | myga | myga-base | cpu | 1 | 11200 | 16 | [wide L7 HF 263.3%](evidence/cross-wide/pairs.jsonl#L7) |
| P | myga | myga-transfer | cpu | 1 | 11200 | 16 | [wide L25 HF 228.8%](evidence/cross-wide/pairs.jsonl#L25) |
| P | myga | myga-base | cpu | 4 | 11200 | 16 | [wide L19 HF 217.4%](evidence/cross-wide/pairs.jsonl#L19) |
| P | myga | myga-transfer | cpu | 4 | 11200 | 16 | [wide L22 HF 209.8%](evidence/cross-wide/pairs.jsonl#L22) |
| P | myga | myga-base | cpu | 8 | 100000 | 16 | Missing |
| P | va | base-2 | cpu | 1 | 6647 | 20 | [wide L10 HF 148.7%](evidence/cross-wide/pairs.jsonl#L10) |
| P | va | amount2-2 | cpu | 1 | 6647 | 22 | [wide L27 HF 151.6%](evidence/cross-wide/pairs.jsonl#L27) |
| P | va | base-2 | cpu | 4 | 6647 | 20 | [wide L21 HF 142.6%](evidence/cross-wide/pairs.jsonl#L21) |
| P | va | amount2-2 | cpu | 4 | 6647 | 22 | [wide L24 HF 114.1%](evidence/cross-wide/pairs.jsonl#L24) |
| P | va | base-2 | cpu | 8 | 100000 | 20 | Missing |
| P | ulsg | ulsg-base | cpu | 1 | 9000 | 15 | [wide L1 HF 226.4%](evidence/cross-wide/pairs.jsonl#L1) |
| P | ulsg | S-fee | cpu | 1 | 9000 | 15 | [wide L26 HF 165.1%](evidence/cross-wide/pairs.jsonl#L26) |
| P | ulsg | ulsg-base | cpu | 4 | 9000 | 15 | [wide L20 HF 180.8%](evidence/cross-wide/pairs.jsonl#L20) |
| P | ulsg | S-fee | cpu | 4 | 9000 | 15 | [wide L23 HF 193.8%](evidence/cross-wide/pairs.jsonl#L23) |
| P | ulsg | ulsg-base | cpu | 8 | 100000 | 15 | Missing |
| C | myga | myga-base | recursive | 1 | 11200 | 16 | [wide L14 HF 127.3%](evidence/cross-wide/pairs.jsonl#L14) |
| C | myga | myga-transfer | recursive | 1 | 11200 | 16 | [compact L3 HF 76.1%](evidence/cross-compact/pairs.jsonl#L3)<br>[compact L4 FH 83.5%](evidence/cross-compact/pairs.jsonl#L4)<br>[wide L40 HF 151.1%](evidence/cross-wide/pairs.jsonl#L40) |
| C | myga | myga-base | recursive | 4 | 11200 | 16 | [wide L28 HF 139.3%](evidence/cross-wide/pairs.jsonl#L28) |
| C | myga | myga-transfer | recursive | 4 | 11200 | 16 | [wide L34 HF 125.9%](evidence/cross-wide/pairs.jsonl#L34) |
| C | myga | myga-base | recursive | 8 | 11200 | 16 | Missing |
| C | va | base-2 | recursive | 1 | 6647 | 20 | [wide L17 HF 122.7%](evidence/cross-wide/pairs.jsonl#L17) |
| C | va | amount2-2 | recursive | 1 | 6647 | 22 | [wide L44 HF 123.8%](evidence/cross-wide/pairs.jsonl#L44) |
| C | va | base-2 | recursive | 4 | 6647 | 20 | [rows L1 HF 142.9%](evidence/cross-rows/pairs.jsonl#L1)<br>[wide L32 HF 93.2%](evidence/cross-wide/pairs.jsonl#L32) |
| C | va | amount2-2 | recursive | 4 | 6647 | 22 | [rows L2 HF 132.2%](evidence/cross-rows/pairs.jsonl#L2)<br>[wide L38 HF 88.0%](evidence/cross-wide/pairs.jsonl#L38) |
| C | va | base-2 | recursive | 8 | 6647 | 20 | Missing |
| C | ulsg | ulsg-base | recursive | 1 | 9000 | 15 | [wide L5 HF 135.3%](evidence/cross-wide/pairs.jsonl#L5) |
| C | ulsg | S-fee | recursive | 1 | 9000 | 15 | [wide L42 HF 106.9%](evidence/cross-wide/pairs.jsonl#L42) |
| C | ulsg | ulsg-base | recursive | 4 | 9000 | 15 | [wide L30 HF 113.4%](evidence/cross-wide/pairs.jsonl#L30) |
| C | ulsg | S-fee | recursive | 4 | 9000 | 15 | [wide L36 HF 122.6%](evidence/cross-wide/pairs.jsonl#L36) |
| C | ulsg | ulsg-base | recursive | 8 | 9000 | 15 | Missing |
| C | myga | myga-base | cpu | 1 | 11200 | 16 | [turbo L3 HF 165.9%](evidence/cross-turbo/pairs.jsonl#L3)<br>[wide L8 HF 88.8%](evidence/cross-wide/pairs.jsonl#L8) |
| C | myga | myga-transfer | cpu | 1 | 11200 | 16 | [compact L1 HF 96.0%](evidence/cross-compact/pairs.jsonl#L1)<br>[compact L2 FH 94.5%](evidence/cross-compact/pairs.jsonl#L2)<br>[compact L8 HF release 97.4%](evidence/cross-compact/pairs.jsonl#L8)<br>[compact L9 FH release 89.9%](evidence/cross-compact/pairs.jsonl#L9)<br>[turbo L9 HF 177.2%](evidence/cross-turbo/pairs.jsonl#L9) |
| C | myga | myga-base | cpu | 4 | 11200 | 16 | [turbo L5 HF 158.6%](evidence/cross-turbo/pairs.jsonl#L5) |
| C | myga | myga-transfer | cpu | 4 | 11200 | 16 | [turbo L7 HF 182.3%](evidence/cross-turbo/pairs.jsonl#L7) |
| C | myga | myga-base | cpu | 8 | 100000 | 16 | Missing |
| C | va | base-2 | cpu | 1 | 6647 | 20 | [compact L11 HF 22.4%](evidence/cross-compact/pairs.jsonl#L11)<br>[fast L1 HF 111.0%](evidence/cross-fast/pairs.jsonl#L1)<br>[prefix L1 HF 51.0%](evidence/cross-prefix/pairs.jsonl#L1)<br>[prefix L2 FH 64.7%](evidence/cross-prefix/pairs.jsonl#L2)<br>[reuse L1 HF 36.6%](evidence/cross-reuse/pairs.jsonl#L1)<br>[split L1 HF 46.7%](evidence/cross-split/pairs.jsonl#L1)<br>[turbo L2 HF 29.3%](evidence/cross-turbo/pairs.jsonl#L2)<br>[wide L11 HF 26.8%](evidence/cross-wide/pairs.jsonl#L11) |
| C | va | amount2-2 | cpu | 1 | 6647 | 22 | [fast L7 HF 111.7%](evidence/cross-fast/pairs.jsonl#L7) |
| C | va | base-2 | cpu | 4 | 6647 | 20 | [fast L3 HF 116.7%](evidence/cross-fast/pairs.jsonl#L3)<br>[prefix L3 HF 48.4%](evidence/cross-prefix/pairs.jsonl#L3) |
| C | va | amount2-2 | cpu | 4 | 6647 | 22 | [fast L6 HF 111.1%](evidence/cross-fast/pairs.jsonl#L6) |
| C | va | base-2 | cpu | 8 | 100000 | 20 | Missing |
| C | ulsg | ulsg-base | cpu | 1 | 9000 | 15 | [compact L10 HF 30.7%](evidence/cross-compact/pairs.jsonl#L10)<br>[turbo L1 HF 136.2%](evidence/cross-turbo/pairs.jsonl#L1)<br>[wide L2 HF 74.4%](evidence/cross-wide/pairs.jsonl#L2) |
| C | ulsg | S-fee | cpu | 1 | 9000 | 15 | [turbo L10 HF 124.8%](evidence/cross-turbo/pairs.jsonl#L10) |
| C | ulsg | ulsg-base | cpu | 4 | 9000 | 15 | [turbo L6 HF 122.9%](evidence/cross-turbo/pairs.jsonl#L6) |
| C | ulsg | S-fee | cpu | 4 | 9000 | 15 | [turbo L8 HF 119.6%](evidence/cross-turbo/pairs.jsonl#L8) |
| C | ulsg | ulsg-base | cpu | 8 | 100000 | 15 | Missing |
| J | myga | myga-base | recursive | 1 | 11200 | 16 | [wide L15 HF 105.8%](evidence/cross-wide/pairs.jsonl#L15) |
| J | myga | myga-transfer | recursive | 1 | 11200 | 16 | [compact L6 HF 76.0%](evidence/cross-compact/pairs.jsonl#L6) |
| J | myga | myga-base | recursive | 4 | 11200 | 16 | Missing |
| J | myga | myga-transfer | recursive | 4 | 11200 | 16 | Missing |
| J | myga | myga-base | recursive | 8 | 11200 | 16 | Missing |
| J | va | base-2 | recursive | 1 | 6647 | 20 | [wide L18 HF 103.2%](evidence/cross-wide/pairs.jsonl#L18) |
| J | va | amount2-2 | recursive | 1 | 6647 | 22 | Missing |
| J | va | base-2 | recursive | 4 | 6647 | 20 | Missing |
| J | va | amount2-2 | recursive | 4 | 6647 | 22 | Missing |
| J | va | base-2 | recursive | 8 | 6647 | 20 | Missing |
| J | ulsg | ulsg-base | recursive | 1 | 9000 | 15 | [wide L6 HF 106.4%](evidence/cross-wide/pairs.jsonl#L6) |
| J | ulsg | S-fee | recursive | 1 | 9000 | 15 | Missing |
| J | ulsg | ulsg-base | recursive | 4 | 9000 | 15 | Missing |
| J | ulsg | S-fee | recursive | 4 | 9000 | 15 | Missing |
| J | ulsg | ulsg-base | recursive | 8 | 9000 | 15 | Missing |
| J | myga | myga-base | cpu | 1 | 11200 | 16 | [wide L9 HF 135.0%](evidence/cross-wide/pairs.jsonl#L9) |
| J | myga | myga-transfer | cpu | 1 | 11200 | 16 | [compact L5 HF 153.2%](evidence/cross-compact/pairs.jsonl#L5)<br>[compact L7 FH 140.4%](evidence/cross-compact/pairs.jsonl#L7) |
| J | myga | myga-base | cpu | 4 | 11200 | 16 | [wide L46 HF 85.2%](evidence/cross-wide/pairs.jsonl#L46) |
| J | myga | myga-transfer | cpu | 4 | 11200 | 16 | Missing |
| J | myga | myga-base | cpu | 8 | 100000 | 16 | Missing |
| J | va | base-2 | cpu | 1 | 6647 | 20 | [dense L1 HF 122.6%](evidence/cross-dense/pairs.jsonl#L1)<br>[fast L2 HF 59.9%](evidence/cross-fast/pairs.jsonl#L2)<br>[interior L1 HF 82.8%](evidence/cross-interior/pairs.jsonl#L1)<br>[reuse L2 HF 41.7% ⚠ launcher](evidence/cross-reuse/pairs.jsonl#L2)<br>[wide L12 HF 31.3% (1156 recoveries)](evidence/cross-wide/pairs.jsonl#L12) |
| J | va | amount2-2 | cpu | 1 | 6647 | 22 | [dense L3 HF 142.7%](evidence/cross-dense/pairs.jsonl#L3) |
| J | va | base-2 | cpu | 4 | 6647 | 20 | [dense L2 HF 130.3%](evidence/cross-dense/pairs.jsonl#L2)<br>[fast L4 HF 62.0% ⚠ launcher](evidence/cross-fast/pairs.jsonl#L4)<br>[fast L5 HF 65.6%](evidence/cross-fast/pairs.jsonl#L5)<br>[interior L2 HF 97.9%](evidence/cross-interior/pairs.jsonl#L2) |
| J | va | amount2-2 | cpu | 4 | 6647 | 22 | [dense L4 HF 195.8%](evidence/cross-dense/pairs.jsonl#L4) |
| J | va | base-2 | cpu | 8 | 100000 | 20 | Missing |
| J | ulsg | ulsg-base | cpu | 1 | 9000 | 15 | [turbo L4 HF 125.1%](evidence/cross-turbo/pairs.jsonl#L4)<br>[wide L3 HF 80.2%](evidence/cross-wide/pairs.jsonl#L3) |
| J | ulsg | S-fee | cpu | 1 | 9000 | 15 | Missing |
| J | ulsg | ulsg-base | cpu | 4 | 9000 | 15 | [turbo L16 HF 114.0%](evidence/cross-turbo/pairs.jsonl#L16) |
| J | ulsg | S-fee | cpu | 4 | 9000 | 15 | Missing |
| J | ulsg | ulsg-base | cpu | 8 | 100000 | 15 | Missing |
