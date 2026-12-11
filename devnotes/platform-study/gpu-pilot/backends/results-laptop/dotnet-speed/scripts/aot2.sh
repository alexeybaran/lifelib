C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
SP=$(dirname "$(readlink -f "$0")")
python3 $SP/patch5.py
# the JIT state's sources changed only under #if AOT: its builds are unchanged code, but their stamps include src/*.cs,
# so rebuild b3-hist (same generated code) to keep its stamp current
bash $SP/bld.sh b3-hist cache,hist | grep -v '^$' | grep -v 'Gen speed'
for m in myga ulsg va dv01; do bash $SP/aot1.sh $m; done
bash $SP/chk.sh b5-aot
