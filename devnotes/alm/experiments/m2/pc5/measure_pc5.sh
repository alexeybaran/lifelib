#!/bin/sh
# PC5: W1 full build, then a one-Cell formula change rebuilt with --incremental (4b79c6b).
# Not under quiet-run (a multi-minute build): wall time with the load average recorded before
# and after each build. nice -n 10, -j 2, one build at a time (machine-sharing rules).
# Usage: measure_pc5.sh WORKDIR (holding w1/ from prepare_w1.py)
set -e
P=$(dirname "$(readlink -f "$0")")
W=$1
cd "$W/w1"
export HOME=/root PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=/home/user/alm_build/m2-mxcy      # modelx: the venv's (cf0da32)
PY=/root/.venv-alm/bin/python
build() {   # $1 label, then mx2cy options
  label=$1; shift
  echo "[$label] loadavg before: $(cut -d' ' -f1-3 /proc/loadavg)" >> ../pc5_runs.log
  s=$(date +%s.%N)
  $PY "$P/rusage.py" nice -n 10 $PY entry.py core_model --sample sample.py --spec spec.py \
      --log-level INFO -j 2 "$@" > ../build_$label.log 2>&1
  e=$(date +%s.%N)
  echo "[$label] wall $(echo "$e - $s" | bc) s; loadavg after: $(cut -d' ' -f1-3 /proc/loadavg)" >> ../pc5_runs.log
  grep -E "Maximum resident|Elapsed" ../build_$label.log >> ../pc5_runs.log
}
build full
# one Cell formula changed (a Run Cell; same value): Run.floor
cp core_model/_m_Path/_m_Run/_mx_classes.py ../Run_mx_classes.orig.py
sed -i 's/        return self.R.cash_floor(self.dm)$/        return self.R.cash_floor(self.dm) * 1.0/' core_model/_m_Path/_m_Run/_mx_classes.py
diff ../Run_mx_classes.orig.py core_model/_m_Path/_m_Run/_mx_classes.py >> ../pc5_runs.log || true
build incr_run_cell --incremental
