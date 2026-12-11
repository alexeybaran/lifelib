C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/cpp-item1
for st in main s3; do for r in 1 2; do for m in myga dv01; do
  b=100000; [ $m = dv01 ] && b=twins1050
  o=~/c1/out/rep/$st-$r/$m; mkdir -p $o
  (cd $C && PILOT_BUILD_DIR=$C/build-$st PILOT_DATA=~/c1/data/$m PILOT_REPS=1 ./run.sh loop-run $m $b 8 f64 $o >/dev/null)
done; done; done
for m in myga dv01; do
  for p in "main-1 main-2" "s3-1 s3-2" "main-1 s3-1"; do set -- $p
    d=$(diff <(cd ~/c1/out/rep/$1/$m && sha256sum *.bin) <(cd ~/c1/out/rep/$2/$m && sha256sum *.bin) >/dev/null && echo same || echo differ)
    echo "$m 8 workers: $1 vs $2: $d"
  done
done
