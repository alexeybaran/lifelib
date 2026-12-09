#!/bin/sh
# usage: builds.sh NAME ...   Runs the named S0a builds one after another, each under the timing
# lock (quiet-run), into /root/alm_build/m2/s0a/b/NAME; appends each summary to b/builds.log.
S=$(cd "$(dirname "$0")" && pwd)
B=/root/alm_build/m2/s0a/b
mkdir -p $B
WT=/home/user/alm_build/m2-s0a
MX=/home/user/alm_build/m2-mxcy:/home/user/alm_build/m2-modelx:$WT
PY=/root/.venv-alm/bin/python
PYCFLAGS=$($PY -c "import sysconfig; print(sysconfig.get_config_var('CFLAGS'))")
SMALL13="--spec small --sample $S/samples/sample_small.py"
SMALL="--shocks 60 $SMALL13"
LITE="--shocks 60 --model lite --spec small --sample $S/samples/sample_lite.py"
LITEA="--shocks 60 --model liteA --spec small --sample $S/samples/sample_small.py"
for name in "$@"; do
  pp=$MX; cflags=""; args=""; cargs="--log-level INFO"; routes=""; realcc=gcc
  case $name in
    full9599)      pp=$WT; cargs="" ;;                      # the existing build: 9599e52, cf0da32
    full)          ;;                                       # 52ed2a8 defaults
    small_O3)      args=$SMALL13 ;;                         # small spec, one close, 13 curves traced
    small_O1)      args=$SMALL13; cflags=-O1 ;;
    small_O0)      args=$SMALL13; cflags=-O0 ;;
    s1_O3)         args=$SMALL ;;                           # as small, one shock (2 curves) traced
    s1_O1)         args=$SMALL; cflags=-O1 ;;
    s1_O0)         args=$SMALL; cflags=-O0 ;;
    s1_twins_O0)   args="$SMALL --book twins"; cflags=-O0 ;;
    s1_collect_O0) args=$SMALL; cflags=-O0; routes=collect ;;
    s1_fullspec_O0) args="--shocks 60 --sample $S/samples/sample_small.py"; cflags=-O0 ;;
    s1_nolock_O0)  args="$SMALL --locked none"; cflags=-O0 ;;
    s1_noactlock_O0) args="$SMALL --locked ESG,Market,Data"; cflags=-O0 ;;
    lite_O3)       args=$LITE ;;
    lite_O1)       args=$LITE; cflags=-O1 ;;
    lite_O0)       args=$LITE; cflags=-O0 ;;
    lite_j1_O0)    args=$LITE; cflags=-O0; cargs="--log-level INFO -j 1" ;;
    lite_twins_O0) args="$LITE --book twins"; cflags=-O0 ;;
    lite_collect_O0) args=$LITE; cflags=-O0; routes=collect ;;
    liteA_O0)      args=$LITEA; cflags=-O0 ;;
    lite_nolock_O0) args="$LITE --locked none"; cflags=-O0 ;;
    lite_clangO0)  args=$LITE; cflags=-O0; realcc=clang ;;
    lite_clangO1)  args=$LITE; cflags=-O1; realcc=clang ;;
    lite_collect_clangO0) args=$LITE; cflags=-O0; realcc=clang; routes=collect ;;
    lite_twins_clangO0) args="$LITE --book twins"; cflags=-O0; realcc=clang ;;
    lite_nolock_clangO0) args="$LITE --locked none"; cflags=-O0; realcc=clang ;;
    s1_clangO0)    args=$SMALL; cflags=-O0; realcc=clang ;;
    full_clangO0)  cflags=-O0; realcc=clang ;;
    *) echo "unknown build $name"; continue ;;
  esac
  echo "== $name $(date -u +%FT%TZ) PYTHONPATH=$pp extra-O=$cflags cc=$realcc S0A_ROUTES=$routes args=$args -- $cargs" >> $B/builds.log
  # CFLAGS in the environment replaces Python's own CFLAGS (setuptools 84): an optimisation
  # level is given as Python's CFLAGS followed by it (the last -O wins); none: CFLAGS unset.
  unset CFLAGS
  if [ -n "$cflags" ]; then export CFLAGS="$PYCFLAGS $cflags"; fi
  env PYTHONPATH=$pp S0A_ROUTES="$routes" S0A_REALCC=$realcc /home/user/alm_build/quiet-run \
    $PY $S/build_cfg.py $B/$name $args -- $cargs >> $B/builds.log 2>&1
  echo "== $name exit $?" >> $B/builds.log
done
