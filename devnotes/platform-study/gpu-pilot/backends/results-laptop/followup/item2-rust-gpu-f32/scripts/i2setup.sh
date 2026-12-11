set -e
F=<scripts-dir>
REPO=~/claude/lifelib
B=$REPO/devnotes/platform-study/gpu-pilot/backends
R=$B/rust-item2
if [ ! -e $R ]; then
  mkdir -p $R /tmp/ra
  (cd $REPO && git archive HEAD devnotes/platform-study/gpu-pilot/backends/rust | tar -x -C /tmp/ra)
  cp -a /tmp/ra/devnotes/platform-study/gpu-pilot/backends/rust/. $R/ && rm -rf /tmp/ra
  ln -s $B/rust/.toolchain $R/.toolchain
  grep -q 'rust-item2' $REPO/.git/info/exclude || echo 'devnotes/platform-study/gpu-pilot/backends/rust-item2/' >> $REPO/.git/info/exclude
  python3 $F/rust_patch.py $B/rust/gen.py $R/gen.py
fi
# the patched generator must give main's model.rs with the switch off
grep -n "hs_reads\|def main" $R/gen.py | head
python3 - <<'EOF'
import re
EOF
grep -n "def data_dir" -A4 $R/rb.py
