set -e
SP=$(dirname "$(readlink -f "$0")")
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
python3 $SP/patch4.py
bash $SP/bld.sh b4-locals cache,hist,locals
for m in myga ulsg dv01; do cmp -s $C/b3-hist/$m/loop-f64/Model.g.cs $C/b4-locals/$m/loop-f64/Model.g.cs && echo "$m: generated code identical to b3" || echo "$m: generated code DIFFERS"; done
bash $SP/chk.sh b4-locals
