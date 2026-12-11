F=<scripts-dir>
C=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends/cpp-item1
cp $F/cppcmp.py $C/
cd $C
for st in ${@:-s1 s2 s3}; do ../.venv/bin/python cppcmp.py check $st; done
