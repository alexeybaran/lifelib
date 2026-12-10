# Diagnostics

92 anomalies. Each with its evidence; the full records are in runs.jsonl (one per command), samples.csv (1 Hz) and drift.json.

## disturbed

- rust asset asset x1 : 1-minute load before it 1.07
- rust loop myga shipped x1 f64: 1-minute load before it 1.06
- rust loop myga timing x8 f64: 1-minute load before it 1.06
- rust loop myga shipped x1 f32: 1-minute load before it 1.06
- rust loop myga timing x8 f32: 1-minute load before it 1.06
- rust loop dv01 shipped x1 f64: 1-minute load before it 1.42
- rust loop dv01 twins1050 x8 f64: 1-minute load before it 1.42
- rust loop dv01 shipped x1 f32: 1-minute load before it 1.8
- rust loop dv01 twins1050 x8 f32: 1-minute load before it 1.8
- cpp asset asset x1 : 1-minute load before it 1.32
- cpp asset asset x1 : 1-minute load before it 1.32
- cpp asset asset x1 : 1-minute load before it 1.32
- cpp loop myga shipped x1 f64: 1-minute load before it 1.29
- cpp loop myga timing x8 f64: 1-minute load before it 1.29
- cpp loop myga shipped x1 f32: 1-minute load before it 1.76
- cpp loop myga timing x8 f32: 1-minute load before it 1.76
- cpp loop dv01 shipped x1 f64: 1-minute load before it 2.07
- cpp loop dv01 twins1050 x8 f64: 1-minute load before it 2.07
- cpp loop dv01 shipped x1 f32: 1-minute load before it 1.9
- cpp loop dv01 twins1050 x8 f32: 1-minute load before it 1.9
- cpp loop myga timing x1 f64: 1-minute load before it 2.39
- dotnet recursive myga shipped x1 : 1-minute load before it 2.28
- dotnet recursive myga timing11200 x8 : 1-minute load before it 2.28
- dotnet recursive dv01 shipped x1 : 1-minute load before it 2.74
- dotnet recursive dv01 twins1050 x8 : 1-minute load before it 2.6
- dotnet asset asset x1 : 1-minute load before it 3.8
- dotnet asset asset x1 : 1-minute load before it 3.8
- dotnet asset asset x1 : 1-minute load before it 3.8
- dotnet loop myga shipped x1 f64: 1-minute load before it 3.37
- dotnet loop myga timing x8 f64: 1-minute load before it 3.37
- dotnet loop myga shipped x1 f32: 1-minute load before it 2.92
- dotnet loop myga timing x8 f32: 1-minute load before it 2.92
- dotnet loop dv01 shipped x1 f64: 1-minute load before it 2.77
- dotnet loop dv01 twins1050 x8 f64: 1-minute load before it 2.77
- dotnet loop dv01 shipped x1 f32: 1-minute load before it 2.85
- dotnet loop dv01 twins1050 x8 f32: 1-minute load before it 2.85
- cpp loop myga timing x1 f64: 1-minute load before it 2.56
- incumbent recursive myga shipped x1 : 1-minute load before it 2.44
- incumbent recursive myga timing11200 x8 : 1-minute load before it 2.32
- incumbent recursive dv01 shipped x1 : 1-minute load before it 2.78
- incumbent recursive dv01 twins1050 x8 : 1-minute load before it 2.78
- incumbent asset asset x1 : 1-minute load before it 3.58
- incumbent asset asset x1 : 1-minute load before it 3.58
- incumbent asset asset x1 : 1-minute load before it 3.58
- cpp loop myga timing x1 f64: 1-minute load before it 3.37
- cpp loop myga timing x1 f64: 1-minute load before it 3.37
- cpp loop myga timing x1 f64: 1-minute load before it 1.19
- cpp loop myga timing x1 f64: 1-minute load before it 1.19
- cpp loop myga timing x1 f64: 1-minute load before it 1.18
- cpp loop myga timing x1 f64: 1-minute load before it 1.16
- cpp loop myga timing x1 f64: 1-minute load before it 1.15
- cpp loop myga timing x1 f64: 1-minute load before it 1.15

## pass spread > 10%

- rust loop myga shipped x1 f64: passes 0.0010, 0.0008, 0.0008
- rust loop myga shipped x1 f32: passes 0.0010, 0.0009, 0.0009
- rust loop dv01 twins1050 x8 f64: passes 0.7757, 0.8109, 0.8844
- cpp loop myga shipped x1 f64: passes 0.0009, 0.0009, 0.0008
- cpp loop myga timing x8 f64: passes 0.1945, 0.2159, 0.1969
- cpp loop dv01 shipped x1 f32: passes 0.0326, 0.0324, 0.0392
- cpp loop myga timing x1 f64: passes 0.7100, 0.5904, 0.5917
- dotnet loop myga timing x8 f32: passes 0.2247, 0.2115, 0.1962
- dotnet loop dv01 shipped x1 f32: passes 0.1161, 0.1158, 0.0589
- dotnet loop dv01 twins1050 x8 f32: passes 0.8260, 0.9167, 0.8101
- cpp loop myga timing x1 f64: passes 0.7293, 1.0335, 0.8929
- cpp loop myga timing x1 f64: passes 0.7631, 0.8428, 0.7708
- cpp loop myga timing x1 f64: passes 0.6822, 0.6117, 0.6386
- cpp loop myga timing x1 f64: passes 0.7544, 0.8007, 0.8866
- cpp loop myga timing x1 f64: passes 0.6879, 0.6020, 0.8696
- cpp loop myga timing x1 f64: passes 1.0673, 1.1186, 0.8278

## prediction off > 2x

- rust loop myga timing x8 f32: predicted 0.077 s, measured 0.191 s
- rust loop dv01 twins1050 x8 f32: predicted 0.415 s, measured 0.904 s
- cpp loop myga timing x8 f64: predicted 0.096 s, measured 0.195 s
- cpp loop myga timing x8 f32: predicted 0.074 s, measured 0.164 s
- cpp loop dv01 twins1050 x8 f32: predicted 0.329 s, measured 0.830 s
- dotnet loop myga shipped x1 f64: predicted 0.001 s, measured 0.004 s
- dotnet loop myga shipped x1 f32: predicted 0.001 s, measured 0.009 s
- dotnet loop myga timing x8 f32: predicted 0.093 s, measured 0.196 s
- dotnet loop dv01 shipped x1 f64: predicted 0.036 s, measured 0.091 s
- dotnet loop dv01 twins1050 x8 f64: predicted 0.466 s, measured 0.981 s
- dotnet loop dv01 shipped x1 f32: predicted 0.029 s, measured 0.059 s
- dotnet loop dv01 twins1050 x8 f32: predicted 0.371 s, measured 0.810 s

## drift > 5%

- calibration cpu cpp myga timing x1 f64: after cpp: 0.5904, after dotnet: 0.7293, after incumbent: 0.7631, phase 1 end: 0.6117, phase 1 start: 0.5921, after rust: 0.8176, after cpp: 0.7544, after dotnet: 0.5983, after incumbent: 0.6020, phase 1 end: 0.8278

## > 2x from the other platforms' median

- rust loop myga shipped 1 f64: 5.729e-05 s/policy against 1.791e-04
- cpp loop myga shipped 1 f64: 5.870e-05 s/policy against 1.784e-04
- dotnet loop myga shipped 1 f64: 2.995e-04 s/policy against 5.799e-05
- rust loop myga shipped 1 f32: 6.157e-05 s/policy against 3.688e-04
- cpp loop myga shipped 1 f32: 6.056e-05 s/policy against 3.693e-04
- dotnet loop myga shipped 1 f32: 6.770e-04 s/policy against 6.106e-05
- dotnet loop dv01 shipped 1 f64: 6.511e-03 s/policy against 2.567e-03

## asset

- rust: process medians 0.0500, 0.0498, 0.0839 differ by more than 5%
- dotnet: process medians 0.1059, 0.1029, 0.0965 differ by more than 5%
- incumbent: process medians 0.0447, 0.0537, 0.0412 differ by more than 5%
- cpp: process medians 0.0499, 0.0425, 0.0407 differ by more than 5%

