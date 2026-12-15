# Retained output checks

The commands rechecked the archived FP64 results against the original modelx fixtures and the paired FP32 and FP64 CPU outputs with the pilot precision checker. Files available in both precisions were paired. GPU kernels were compiled in the original run. The available results here are CPU outputs.

## FP64 shipped · check-image/codon/myga/f64

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-image/julia/myga/f64

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-jit/codon/myga/f64

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-layout/codon/myga/f64

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-lifecycle/codon/myga/optimized-demo

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-lifecycle/julia/myga/optimized-demo

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-recursive/julia/myga

```text
  pols_if: 6930 of 6930 within tolerance, 6930 bit-equal, max abs difference 0.000e+00
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 110880 bit-equal; max abs difference 0.000e+00
timing_myga.json: all fields present (information)
shipped: PASS
```

## FP64 shipped · codon/myga/f64

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · codon/myga

```text
  pols_if: 6930 of 6930 within tolerance, 6930 bit-equal, max abs difference 0.000e+00
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 110880 bit-equal; max abs difference 0.000e+00
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 shipped · julia/myga/f64

```text
  pols_if: 6930 of 6930 within tolerance, 1010 bit-equal, max abs difference 1.443e-15
myga_results.bin: 110880 of 110880 within tolerance (abs 1e-6 + rel 1e-10); 55375 bit-equal; max abs difference 2.352e-08
timing_myga.json: missing (information)
shipped: PASS
```

## FP64 timing · check-image/julia/myga/f64

```text
  pols_if: 495 of 495 within tolerance, 0 bit-equal, max abs difference 1.703e-09
myga_totals.bin: 7920 of 7920 within tolerance (abs 1e-6 + rel 1e-10); 2961 bit-equal; max abs difference 7.896e-04
timing_myga.json: missing (information)
timing: PASS
```

## FP64 timing · codon/myga/f64

```text
  pols_if: 495 of 495 within tolerance, 106 bit-equal, max abs difference 1.819e-10
myga_totals.bin: 7920 of 7920 within tolerance (abs 1e-6 + rel 1e-10); 3350 bit-equal; max abs difference 8.240e-04
timing_myga.json: missing (information)
timing: PASS
```

## FP64 shipped · check-image/julia/ulsg/f64

```text
  pols_if: 6813 of 6813 within tolerance, 4454 bit-equal, max abs difference 4.552e-15
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 90570 bit-equal; max abs difference 5.771e-10
timing_unseen.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-lifecycle/codon/ulsg/optimized-demo

```text
  pols_if: 6813 of 6813 within tolerance, 4454 bit-equal, max abs difference 4.552e-15
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 90570 bit-equal; max abs difference 5.771e-10
timing_unseen.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-lifecycle/julia/ulsg/optimized-demo

```text
  pols_if: 6813 of 6813 within tolerance, 4454 bit-equal, max abs difference 4.552e-15
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 90570 bit-equal; max abs difference 5.771e-10
timing_unseen.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-recursive/codon/ulsg

```text
  pols_if: 6813 of 6813 within tolerance, 6813 bit-equal, max abs difference 0.000e+00
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 102195 bit-equal; max abs difference 0.000e+00
timing_unseen.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-recursive/julia/ulsg

```text
  pols_if: 6813 of 6813 within tolerance, 6813 bit-equal, max abs difference 0.000e+00
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 102195 bit-equal; max abs difference 0.000e+00
timing_unseen.json: all fields present (information)
shipped: PASS
```

## FP64 shipped · codon/ulsg/f64

```text
  pols_if: 6813 of 6813 within tolerance, 4454 bit-equal, max abs difference 4.552e-15
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 90570 bit-equal; max abs difference 5.771e-10
timing_unseen.json: missing (information)
shipped: PASS
```

## FP64 shipped · julia/ulsg/f64

```text
  pols_if: 6813 of 6813 within tolerance, 4454 bit-equal, max abs difference 4.552e-15
unseen_results.bin: 102195 of 102195 within tolerance (abs 1e-6 + rel 1e-10); 90570 bit-equal; max abs difference 5.771e-10
timing_unseen.json: missing (information)
shipped: PASS
```

## FP64 timing · codon/ulsg/f64

```text
  pols_if: 757 of 757 within tolerance, 178 bit-equal, max abs difference 1.887e-10
unseen_totals.bin: 11355 of 11355 within tolerance (abs 1e-6 + rel 1e-10); 8259 bit-equal; max abs difference 7.600e-06
timing_unseen.json: missing (information)
timing: PASS
```

## FP64 timing · julia/ulsg/f64

```text
  pols_if: 757 of 757 within tolerance, 178 bit-equal, max abs difference 1.887e-10
unseen_totals.bin: 11355 of 11355 within tolerance (abs 1e-6 + rel 1e-10); 8259 bit-equal; max abs difference 7.600e-06
timing_unseen.json: missing (information)
timing: PASS
```

## FP64 shipped · check-image/julia/va/f64

```text
  pols_if: 16905 of 16905 within tolerance, 2802 bit-equal, max abs difference 8.715e-15
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 236322 bit-equal; max abs difference 3.754e-08
timing_va.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-inlining/julia/va/optimized-demo

```text
  pols_if: 16905 of 16905 within tolerance, 2802 bit-equal, max abs difference 8.715e-15
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 236322 bit-equal; max abs difference 3.754e-08
timing_va.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-lifecycle/codon/va/optimized-demo

```text
  pols_if: 16905 of 16905 within tolerance, 2792 bit-equal, max abs difference 8.715e-15
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 236288 bit-equal; max abs difference 3.754e-08
timing_va.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-lifecycle/julia/va/optimized-demo

```text
  pols_if: 16905 of 16905 within tolerance, 2802 bit-equal, max abs difference 8.715e-15
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 236322 bit-equal; max abs difference 3.754e-08
timing_va.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-recursive/codon/va

```text
  pols_if: 16905 of 16905 within tolerance, 16905 bit-equal, max abs difference 0.000e+00
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 338100 bit-equal; max abs difference 0.000e+00
timing_va.json: missing (information)
shipped: PASS
```

## FP64 shipped · check-recursive/julia/va

```text
  pols_if: 16905 of 16905 within tolerance, 16905 bit-equal, max abs difference 0.000e+00
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 338100 bit-equal; max abs difference 0.000e+00
timing_va.json: all fields present (information)
shipped: PASS
```

## FP64 shipped · codon/va/f64

```text
  pols_if: 16905 of 16905 within tolerance, 2792 bit-equal, max abs difference 8.715e-15
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 236288 bit-equal; max abs difference 3.754e-08
timing_va.json: missing (information)
shipped: PASS
```

## FP64 shipped · julia/va/f64

```text
  pols_if: 16905 of 16905 within tolerance, 2802 bit-equal, max abs difference 8.715e-15
va_results.bin: 338100 of 338100 within tolerance (abs 1e-6 + rel 1e-10); 236322 bit-equal; max abs difference 3.754e-08
timing_va.json: missing (information)
shipped: PASS
```

## FP64 timing · check-inlining/julia/va/f64

```text
  pols_if: 735 of 735 within tolerance, 37 bit-equal, max abs difference 6.821e-11
va_totals.bin: 14700 of 14700 within tolerance (abs 1e-6 + rel 1e-10); 4654 bit-equal; max abs difference 2.491e-05
timing_va.json: missing (information)
timing: PASS
```

## FP64 timing · codon/va/f64

```text
  pols_if: 735 of 735 within tolerance, 37 bit-equal, max abs difference 6.821e-11
va_totals.bin: 14700 of 14700 within tolerance (abs 1e-6 + rel 1e-10); 4652 bit-equal; max abs difference 2.491e-05
timing_va.json: missing (information)
timing: PASS
```

## FP64 timing · julia/va/f64

```text
  pols_if: 735 of 735 within tolerance, 37 bit-equal, max abs difference 6.821e-11
va_totals.bin: 14700 of 14700 within tolerance (abs 1e-6 + rel 1e-10); 4654 bit-equal; max abs difference 2.491e-05
timing_va.json: missing (information)
timing: PASS
```

## FP32 precision · codon/myga

```text
(i) monthly totals, shipped book: PASS  worst rel 1.27e-04, at mva_pp month 238, limit 0.001
(i) monthly totals, timing book: PASS  worst rel 1.27e-04, at mva_pp month 238, limit 0.001
(ii) cash-flow sums, shipped book: PASS  worst rel 5.98e-07, at claims_maturity, limit 1e-05
(ii) cash-flow sums, timing book: PASS  worst rel 5.98e-07, at claims_maturity, limit 1e-05
(iii) state per policy, shipped book: PASS  worst (of policy max) 1.37e-05, at mva_pp policy 2 month 30, limit 0.001
(iv) discrete outcomes, shipped book: PASS  differing cell values 0, differing discrete quantities 0, cells [], first None
precision myga: PASS
```

## FP32 precision · codon/ulsg

```text
(i) monthly totals, shipped book: PASS  worst rel 3.48e-05, at net_cf month 265, limit 0.001
(i) monthly totals, timing book: PASS  worst rel 3.48e-05, at net_cf month 265, limit 0.001
(ii) cash-flow sums, shipped book: PASS  worst rel 1.36e-07, at premiums, limit 1e-05
(ii) cash-flow sums, timing book: PASS  worst rel 1.36e-07, at premiums, limit 1e-05
(iii) state per policy, shipped book: PASS  worst (of policy max) 1.29e-04, at sg_pp policy 2 month 731, limit 0.001
(iv) discrete outcomes, shipped book: PASS  differing cell values 0, differing discrete quantities 0, cells [], first None
precision ulsg: PASS
```

## FP32 precision · codon/va

```text
(i) monthly totals, shipped book: PASS  worst rel 9.47e-05, at surr_benefit_pp month 719, limit 0.001
(i) monthly totals, timing book: PASS  worst rel 9.47e-05, at surr_benefit_pp month 719, limit 0.001
(ii) cash-flow sums, shipped book: PASS  worst rel 2.91e-06, at surr_benefit_pp, limit 1e-05
(ii) cash-flow sums, timing book: PASS  worst rel 2.91e-06, at surr_benefit_pp, limit 1e-05
(iii) state per policy, shipped book: PASS  worst (of policy max) 1.29e-05, at sa_pp_1 policy 6 month 719, limit 0.001
(iv) discrete outcomes, shipped book: PASS  differing cell values 0, differing discrete quantities 0, cells [], first None
precision va: PASS
```

## FP32 precision · julia/myga

```text
files: timing totals: not compared (missing in both folders)
(i) monthly totals, shipped book: PASS  worst rel 1.27e-04, at mva_pp month 238, limit 0.001
(ii) cash-flow sums, shipped book: PASS  worst rel 5.98e-07, at claims_maturity, limit 1e-05
(iii) state per policy, shipped book: PASS  worst (of policy max) 1.37e-05, at mva_pp policy 2 month 30, limit 0.001
(iv) discrete outcomes, shipped book: PASS  differing cell values 0, differing discrete quantities 0, cells [], first None
precision myga: PASS
```

## FP32 precision · julia/ulsg

```text
files: timing totals: not compared (missing in both folders)
(i) monthly totals, shipped book: PASS  worst rel 3.48e-05, at net_cf month 265, limit 0.001
(ii) cash-flow sums, shipped book: PASS  worst rel 1.36e-07, at premiums, limit 1e-05
(iii) state per policy, shipped book: PASS  worst (of policy max) 1.29e-04, at sg_pp policy 2 month 731, limit 0.001
(iv) discrete outcomes, shipped book: PASS  differing cell values 0, differing discrete quantities 0, cells [], first None
precision ulsg: PASS
```

## FP32 precision · julia/va

```text
files: timing totals: not compared (missing in both folders)
(i) monthly totals, shipped book: PASS  worst rel 9.47e-05, at surr_benefit_pp month 719, limit 0.001
(ii) cash-flow sums, shipped book: PASS  worst rel 2.91e-06, at surr_benefit_pp, limit 1e-05
(iii) state per policy, shipped book: PASS  worst (of policy max) 1.29e-05, at sa_pp_1 policy 6 month 719, limit 0.001
(iv) discrete outcomes, shipped book: PASS  differing cell values 0, differing discrete quantities 0, cells [], first None
precision va: PASS
```
