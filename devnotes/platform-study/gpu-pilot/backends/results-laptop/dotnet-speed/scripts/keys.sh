cd ~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/dotnet-speed/b3-hist
for m in myga ulsg va dv01; do
  echo "== $m"
  grep -o 'static [a-z]* Y[0-9]*(.*long k = [^;]*; [^}]*s.yr[0-9]* = [^;]*;' $m/loop-f64/Model.g.cs | sed -E 's/\(Book B, ref [A-Za-z]+ s, long t[^)]*\)//; s/int e = s.err; s.err = 0; //' | cut -c1-240
  grep -o 's.cb[0-9]* = [^;]*;' $m/loop-f64/Model.g.cs | cut -c1-200
done
