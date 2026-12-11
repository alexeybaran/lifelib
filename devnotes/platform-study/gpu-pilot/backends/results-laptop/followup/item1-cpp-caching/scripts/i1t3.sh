C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/cpp-item1
D=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed
mkdir -p ~/c1/cmp2
echo "load: $(cut -d' ' -f1-3 /proc/loadavg)"
cd $C
for b in s1 s2 s3; do
  echo "== main vs $b (1 worker)"
  ../.venv/bin/python cppcmp.py cmp ~/c1/cmp2/main--$b.json main $b
done
echo "== s1 vs s3 (1 worker)"
../.venv/bin/python cppcmp.py cmp ~/c1/cmp2/s1--s3.json s1 s3
for w in 8 16; do
  echo "== main vs s3, $w workers, 100000 (dv01 twins1050)"
  ../.venv/bin/python cppcmp.py cmp ~/c1/cmp2/main--s3-w$w.json main s3 "" $w 100000
done
echo "== dotnet b0-main vs b3-hist (1 worker), same session"
cd $D && python3 compare.py ~/c1/cmp2/dotnet b0-main $D/b0-main b3-hist $D/b3-hist 2>&1 | tail -5
echo "load end: $(cut -d' ' -f1-3 /proc/loadavg)"
