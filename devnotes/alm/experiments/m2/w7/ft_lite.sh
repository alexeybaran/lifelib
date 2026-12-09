#!/bin/sh
# Candidate 4, the liability: N3's lite liability (horizon 600) built for 3.14t with the W7 compiler
# (clang -O0, S0a's prototyping build), then Valuation.collect(-1, 1, -1) with 1 and 4 collect
# workers on 3.14t, against N3's 3.13 build liab_O3 (digests: results/ft.jsonl, kind lite).
# Run under quiet-run.
S=$(cd "$(dirname "$0")" && pwd)
W=/root/alm_build/m2/w7
N3=/home/user/alm_build/m2-w7/devnotes/alm/experiments/m2/n3
B1050=/root/alm_build/m2/native-analysis/book1050
FT=$W/venv-ft-build/bin/python
MX=/home/user/alm_build/m2-w7-mxcy:/home/user/alm_build/m2-modelx:/home/user/alm_build/m2-w7
if [ ! -f $W/ft/liab_ft/model_cy/__init__.py ]; then
  mkdir -p $W/ft
  PYCFLAGS=$($FT -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))")
  a=$(date +%s)
  env PYTHONPATH=$MX S0A_REALCC=clang CFLAGS="$PYCFLAGS -O0" \
    $FT $N3/build_liab.py $W/ft/liab_ft --shocks 60 --model lite --spec small \
    --sample $N3/samples/sample_liab.py -- --log-level INFO > $W/ft/liab_ft_build.log 2>&1
  echo "liab_ft exit $? $(( $(date +%s) - a )) s" >> $W/ft/build_times.txt
fi
export PYTHONPATH=/home/user/alm_build/m2-w7:/home/user/alm_build/m2-modelx PYTHONDONTWRITEBYTECODE=1
for i in 1 2 3; do
  for book in own $B1050; do
    for wk in 1 4; do
      W7_TIMEFILE=ft.jsonl W7_WORKERS=$wk $FT $S/lock_run.py lite $W/ft/liab_ft $book
      W7_TIMEFILE=ft.jsonl W7_WORKERS=$wk /root/.venv-alm/bin/python $S/lock_run.py lite /root/alm_build/m2/n3/b/liab_O3 $book
    done
  done
done
