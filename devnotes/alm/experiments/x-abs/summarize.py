"""Tables from results/bench_v1.jsonl (reps b, c; its rep-a rows predate the final builds) or another file, e.g. results/bench_a.jsonl."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
f = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'results' / 'bench_v1.jsonl'
rows = [json.loads(x) for x in open(f)]
print(f'{"rep":3} {"rt":8} {"tag":4} {"n":>6} {"what":7} {"d":>2} {"nest":>4} {"rev":>3} {"alive":>5} {"wk":>2} '
      f'{"wall_min":>9} {"wall_med":>9} {"cpu_min":>8} {"ns/lm":>7} {"peakMB":>7} {"afterMB":>7} {"load":>5}')
for r in rows:
    wm = r.get('wall_min', r.get('wall'))
    print(f'{r["rep"]:3} {r["rt"]:8} {r["tag"]:4} {r["n"]:>6} {r["what"]:7} {r["date"]:>2} '
          f'{r.get("nested", 0):>4} {r.get("revolve", 0):>3} {r.get("alive_at", -1):>5} {r["workers"]:>2} '
          f'{wm:9.4f} {r.get("wall_med", wm):9.4f} {r.get("cpu_min", r.get("cpu", 0)):8.4f} '
          f'{r.get("ns_per_loan_month", 0):7.1f} {r["peak_rss"]:7.0f} {r.get("rss_after", 0):7.0f} '
          f'{r["load_start"]:5.2f}')
kb = HERE / 'results' / 'kbench.jsonl'
if kb.exists() and f.name == 'bench_v1.jsonl':
    print('\nkernel alone, six views of a date (s): views (6 calls) / multi (1 nested call) / multiT')
    for line in open(kb):
        r = json.loads(line)
        print(f'n={r["n"]} v={r["v"]} gil={r["gil"]} views {r["views_min"]:.4f} multi {r["multi_min"]:.4f} '
              f'multiT({r["threads"]}) {r["multiT_min"]:.4f}  ns/lm {r["views_ns_lm"]:.1f}/{r["multi_ns_lm"]:.1f}/'
              f'{r["multiT_ns_lm"]:.1f}  diff {r["max_rel_diff"]:.1e}')
