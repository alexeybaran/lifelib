# Which host each timing ran on

The container moved to another machine at its third restart (kernel 6.18.44-fc-v1045 ->
-v1098). Host B is described in `host_B_lscpu.txt`; host A's CPU was not recorded.
Compare timings only within one host.

| Host | `timing.json` tags / files |
|---|---|
| A | `lib313-twins1050 *`, `lib313-hetero2000 *`, `tight313-twins1050 *` (campaign.sh) |
| B | `hostB-lib313-hetero2000 *`, `lib314t-hetero2000 *` (collect and pooled), `tight313-hetero2000 *`, `denserate314t-*`, `*compressed10000k1000*`, `scaling_probe_*`, `rerun/` |

Accuracy results (`accuracy_hetero2000.json`, `compression_hetero10000.json`) do not depend on
the host (single-thread results are bit-equal across hosts, builds and interpreters).
