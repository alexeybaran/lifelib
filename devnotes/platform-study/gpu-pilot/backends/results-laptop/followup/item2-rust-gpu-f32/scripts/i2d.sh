F=<scripts-dir>
B=~/claude/lifelib/devnotes/platform-study/gpu-pilot/backends
mkdir -p ~/c2/ptx
for p in f32 f64; do
  # rb_main's parameter list ends at the first ")" line after ".entry rb_main("; insert the directive after it
  awk 'BEGIN{e=0} {print} /\.entry rb_main\(/{e=1} e==1 && /^\)/{print ".maxntid 128, 1, 1"; e=2}' $B/rust/build/myga/$p/kernel.ptx > ~/c2/ptx/rust-myga-$p-maxntid.ptx
  grep -n -A1 '^)' ~/c2/ptx/rust-myga-$p-maxntid.ptx | head -3
done
export CUDA_CACHE_DISABLE=1
cd ~/c2 && python3 $F/ptxinfo.py rust32=$B/rust/build/myga/f32/kernel.ptx rust32nt=$HOME/c2/ptx/rust-myga-f32-maxntid.ptx cpp32=$B/cpp/build/myga/f32/bin/kernel.ptx rust64=$B/rust/build/myga/f64/kernel.ptx rust64nt=$HOME/c2/ptx/rust-myga-f64-maxntid.ptx cpp64=$B/cpp/build/myga/f64/bin/kernel.ptx --json ~/c2/ptxinfo-myga2.json 2>&1 | grep -v 'loops :\|kernel:'
python3 -c "
import json; d=json.load(open('~/c2/ptxinfo-myga2.json'))
for k,v in d.items(): print(k, repr(v['jit_log'][:600]))
"
