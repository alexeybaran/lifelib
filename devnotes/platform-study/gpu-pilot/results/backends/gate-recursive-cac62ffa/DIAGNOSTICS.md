# Diagnostics

92 anomalies. Each with its evidence; the full records are in runs.jsonl (one per command), samples.csv (1 Hz) and drift.json.

## disturbed

- julia recursive myga shipped x1 : 1-minute load before it 1.16
- julia recursive myga timing11200 x8 : 1-minute load before it 1.16
- julia recursive ulsg shipped x1 : 1-minute load before it 1.62
- julia recursive ulsg timing9000 x8 : 1-minute load before it 1.62
- julia recursive va shipped x1 : 1-minute load before it 1.62
- julia recursive va timing6647 x8 : 1-minute load before it 1.57
- julia recursive dv01 shipped x1 : 1-minute load before it 1.57
- julia recursive dv01 twins1050 x8 : 1-minute load before it 1.53
- julia asset asset x1 : 1-minute load before it 2.44
- julia asset asset x1 : 1-minute load before it 2.33
- julia asset asset x1 : 1-minute load before it 2.33
- rust recursive myga shipped x1 : 1-minute load before it 2.33
- rust recursive myga timing11200 x8 : 1-minute load before it 2.33
- rust recursive ulsg shipped x1 : 1-minute load before it 2.78
- rust recursive ulsg timing9000 x8 : 1-minute load before it 2.78
- rust recursive va shipped x1 : 1-minute load before it 2.78
- rust recursive va timing6647 x8 : 1-minute load before it 2.88
- rust recursive dv01 shipped x1 : 1-minute load before it 2.88
- rust recursive dv01 twins1050 x8 : 1-minute load before it 2.88
- rust asset asset x1 : 1-minute load before it 3.59
- rust asset asset x1 : 1-minute load before it 3.59
- rust asset asset x1 : 1-minute load before it 3.59
- dotnet recursive myga shipped x1 : 1-minute load before it 3.38
- dotnet recursive myga timing11200 x8 : 1-minute load before it 3.38
- dotnet recursive ulsg shipped x1 : 1-minute load before it 3.38
- dotnet recursive ulsg timing9000 x8 : 1-minute load before it 3.19
- dotnet recursive va shipped x1 : 1-minute load before it 3.19
- dotnet recursive va timing6647 x8 : 1-minute load before it 3.19
- dotnet recursive dv01 shipped x1 : 1-minute load before it 3.65
- dotnet recursive dv01 twins1050 x8 : 1-minute load before it 3.44
- dotnet asset asset x1 : 1-minute load before it 4.14
- dotnet asset asset x1 : 1-minute load before it 4.14
- dotnet asset asset x1 : 1-minute load before it 3.89
- codon recursive myga shipped x1 : 1-minute load before it 3.89
- codon recursive myga timing11200 x8 : 1-minute load before it 3.89
- codon recursive ulsg shipped x1 : 1-minute load before it 4.22
- codon recursive ulsg timing9000 x8 : 1-minute load before it 4.22
- codon recursive va shipped x1 : 1-minute load before it 4.24
- codon recursive va timing6647 x8 : 1-minute load before it 4.24
- codon recursive dv01 shipped x1 : 1-minute load before it 4.54
- codon recursive dv01 twins1050 x8 : 1-minute load before it 4.26
- codon asset asset x1 : 1-minute load before it 4.08
- codon asset asset x1 : 1-minute load before it 4.08
- codon asset asset x1 : 1-minute load before it 4.08
- mojo recursive myga shipped x1 : 1-minute load before it 4.08
- mojo recursive myga timing11200 x8 : 1-minute load before it 4.08
- mojo recursive ulsg shipped x1 : 1-minute load before it 4.31
- mojo recursive ulsg timing9000 x8 : 1-minute load before it 4.31
- mojo recursive va shipped x1 : 1-minute load before it 4.37
- mojo recursive va timing6647 x8 : 1-minute load before it 4.37
- mojo recursive dv01 shipped x1 : 1-minute load before it 4.42
- mojo recursive dv01 twins1050 x8 : 1-minute load before it 4.38
- mojo asset asset x1 : 1-minute load before it 4.82
- mojo asset asset x1 : 1-minute load before it 4.52
- mojo asset asset x1 : 1-minute load before it 4.52
- cpp asset asset x1 : 1-minute load before it 4.52
- cpp asset asset x1 : 1-minute load before it 4.23
- cpp asset asset x1 : 1-minute load before it 4.23
- incumbent recursive myga shipped x1 : 1-minute load before it 4.23
- incumbent recursive myga timing11200 x8 : 1-minute load before it 4.23
- incumbent recursive ulsg shipped x1 : 1-minute load before it 4.23
- incumbent recursive ulsg timing9000 x8 : 1-minute load before it 4.06
- incumbent recursive va shipped x1 : 1-minute load before it 4.06
- incumbent recursive va timing6647 x8 : 1-minute load before it 4.06
- incumbent recursive dv01 shipped x1 : 1-minute load before it 4.15
- incumbent recursive dv01 twins1050 x8 : 1-minute load before it 4.15
- incumbent asset asset x1 : 1-minute load before it 4.52
- incumbent asset asset x1 : 1-minute load before it 4.52
- incumbent asset asset x1 : 1-minute load before it 4.52

## pass spread > 10%

- julia asset asset x1 : passes 0.0376, 0.0715, 0.0362, 0.0331, 0.0312, 0.0378, 0.0567, 0.0341, 0.0343, 0.0341, 0.0566, 0.0335, 0.0339, 0.0346, 0.0337, 0.0340, 0.0347, 0.0370, 0.0375, 0.0361, 0.0346, 0.0346, 0.0342, 0.0325, 0.0324
- julia asset asset x1 : passes 0.0356, 0.0714, 0.0329, 0.0337, 0.0347, 0.0347, 0.0551, 0.0349, 0.0343, 0.0352, 0.0603, 0.0346, 0.0337, 0.0395, 0.0352, 0.0346, 0.0353, 0.0340, 0.0329, 0.0344, 0.0339, 0.0331, 0.0335, 0.0332, 0.0338
- julia asset asset x1 : passes 0.0346, 0.0628, 0.0331, 0.0330, 0.0333, 0.0340, 0.0535, 0.0347, 0.0336, 0.0333, 0.0553, 0.0330, 0.0327, 0.0329, 0.0334, 0.0330, 0.0321, 0.0327, 0.0336, 0.0339, 0.0333, 0.0333, 0.0352, 0.0350, 0.0333
- rust asset asset x1 : passes 0.0463, 0.0408, 0.0412, 0.0406, 0.0412, 0.0410, 0.0412, 0.0416, 0.0405, 0.0407, 0.0406, 0.0407, 0.0420, 0.0513, 0.0425, 0.0410, 0.0409, 0.0405, 0.0441, 0.0422, 0.0402, 0.0425, 0.0393, 0.0372, 0.0376
- rust asset asset x1 : passes 0.0380, 0.0440, 0.0436, 0.0404, 0.0397, 0.0436, 0.0410, 0.0421, 0.0410, 0.0454, 0.0437, 0.0407, 0.0408, 0.0413, 0.0418, 0.0400, 0.0407, 0.0401, 0.0406, 0.0411, 0.0401, 0.0403, 0.0400, 0.0405, 0.0444
- dotnet asset asset x1 : passes 0.0562, 0.0575, 0.0563, 0.0558, 0.0582, 0.0618, 0.0630, 0.0551, 0.0550, 0.0545, 0.0554, 0.0565, 0.0556, 0.0552, 0.0553, 0.0558, 0.0560, 0.0549, 0.0549, 0.0547, 0.0552, 0.0561, 0.0564, 0.0563, 0.0537
- dotnet asset asset x1 : passes 0.0557, 0.0574, 0.0573, 0.0562, 0.0557, 0.0561, 0.0564, 0.0560, 0.0559, 0.0563, 0.0569, 0.0566, 0.0596, 0.0567, 0.0566, 0.0616, 0.0653, 0.0602, 0.0665, 0.0643, 0.0620, 0.0605, 0.0575, 0.0557, 0.0626
- codon asset asset x1 : passes 0.0454, 0.0452, 0.0453, 0.0449, 0.0445, 0.0448, 0.0445, 0.0442, 0.0449, 0.0454, 0.0445, 0.0450, 0.0537, 0.0553, 0.0426, 0.0528, 0.0419, 0.0419, 0.0418, 0.0415, 0.0417, 0.0419, 0.0420, 0.0411, 0.0413
- mojo asset asset x1 : passes 0.0358, 0.0359, 0.0361, 0.0358, 0.0361, 0.0360, 0.0362, 0.0361, 0.0362, 0.0365, 0.0361, 0.0359, 0.0359, 0.0363, 0.0369, 0.0364, 0.0414, 0.0358, 0.0428, 0.0365, 0.0364, 0.0365, 0.0361, 0.0424, 0.0379
- mojo asset asset x1 : passes 0.0367, 0.0362, 0.0387, 0.0363, 0.0415, 0.0359, 0.0380, 0.0366, 0.0372, 0.0370, 0.0365, 0.0364, 0.0367, 0.0373, 0.0369, 0.0363, 0.0364, 0.0369, 0.0375, 0.0364, 0.0368, 0.0378, 0.0368, 0.0365, 0.0406
- incumbent asset asset x1 : passes 0.0349, 0.0349, 0.0349, 0.0350, 0.0347, 0.0351, 0.0361, 0.0359, 0.0358, 0.0350, 0.0353, 0.0363, 0.0385, 0.0389, 0.0352, 0.0365, 0.0348, 0.0346, 0.0348, 0.0346, 0.0350, 0.0351, 0.0347, 0.0348, 0.0345
- incumbent asset asset x1 : passes 0.0350, 0.0352, 0.0351, 0.0361, 0.0357, 0.0350, 0.0351, 0.0349, 0.0353, 0.0350, 0.0347, 0.0350, 0.0349, 0.0346, 0.0461, 0.0347, 0.0342, 0.0343, 0.0385, 0.0354, 0.0346, 0.0350, 0.0364, 0.0346, 0.0353
- incumbent asset asset x1 : passes 0.0352, 0.0349, 0.0347, 0.0348, 0.0345, 0.0348, 0.0353, 0.0353, 0.0360, 0.0371, 0.0356, 0.0352, 0.0335, 0.0316, 0.0321, 0.0314, 0.0312, 0.0367, 0.0332, 0.0321, 0.0317, 0.0323, 0.0353, 0.0341, 0.0353

## start-up > 10 s

- codon recursive dv01 twins1050 x8 : 12.6 s (wall 16.5 s)

## > 2x from the other platforms' median

- mojo recursive dv01 twins1050 8 None: 4.129e-03 s/policy against 1.737e-03

## asset

- julia: process 0: first five warm runs 0.0419 s against last five 0.0337 s
- julia: process 1: first five warm runs 0.0417 s against last five 0.0335 s
- julia: process 2: first five warm runs 0.0394 s against last five 0.0340 s
- rust: process medians 0.0410, 0.0408, 0.0372 differ by more than 5%
- rust: process 0: first five warm runs 0.0420 s against last five 0.0394 s
- dotnet: process 2: first five warm runs 0.0564 s against last five 0.0597 s
- codon: process 2: first five warm runs 0.0451 s against last five 0.0416 s
- mojo: process 1: first five warm runs 0.0359 s against last five 0.0379 s

