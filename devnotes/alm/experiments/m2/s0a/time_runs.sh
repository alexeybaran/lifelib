#!/bin/sh
# usage (under the lock): quiet-run sh time_runs.sh OUT ROUNDS BUILD [run_cfg.py args ...]
# ROUNDS fresh processes on core 3, each one run_cfg.py run; appends one JSON line per round to
# OUT. PYTHONPATH is taken from the caller.
S=$(dirname "$0")
OUT=$1; ROUNDS=$2; shift 2
echo "# $(date -u +%FT%TZ) PYTHONPATH=$PYTHONPATH args: $*" >> "$OUT"
for i in $(seq 1 "$ROUNDS"); do
  taskset -c 3 /root/.venv-alm/bin/python "$S/run_cfg.py" "$@" --quiet | tail -1 >> "$OUT"
done
