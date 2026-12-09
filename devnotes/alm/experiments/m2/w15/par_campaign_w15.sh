#!/bin/sh
# W15 parallel scaling under quiet-run: whole valuations (4 copies of A's 5 stresses + lapse = 24)
# by 1, 2, 4 workers; processes and threads; GIL build and free-threaded 3.14t; 3 repeats;
# unpinned.  W14's builds and par_w14.py (gc.collect and malloc_trim per release, as W14 ran it)
# before, W15's after (no gc.collect); the mmap threshold for both.  -> results/par.jsonl
cd "$(dirname "$0")"
export MALLOC_MMAP_THRESHOLD_=131072
exec /home/user/alm_build/quiet-run sh -c '
W14="../w14/par_w14.py"
FT14="W14_BUILD=/root/alm_build/m2/w14/b_O3_ft W14_LIAB=/root/alm_build/m2/w14/liab_O3_ft ALM_KERN17=/root/alm_build/m2/w14/kern17_ft ALM_NATIVE=/root/alm_build/m2/w14/native_ft ALMCORE_PATH=/root/alm_build/core1/pkg314t"
FT15="W15_BUILD=/root/alm_build/m2/w15/b_O3_ft W14_LIAB=/root/alm_build/m2/w15/liab_O3_ft ALM_KERN17=/root/alm_build/m2/w14/kern17_ft ALM_NATIVE=/root/alm_build/m2/w15/native_ft ALMCORE_PATH=/root/alm_build/core1/pkg314t"
O=OUT=$(pwd)/results/par.jsonl
for r in 1 2 3; do
  for k in 1 2 4; do
    env $O TAG=w14_gil_proc_$k /root/.venv-alm/bin/python $W14 proc $k 5000 4 --lapse
    env $O TAG=w15_gil_proc_$k /root/.venv-alm/bin/python par_w15.py proc $k 5000 4 --lapse
    env $O $FT14 TAG=w14_ft_thread_$k /root/.venv-alm-ft/bin/python $W14 thread $k 5000 4 --lapse
    env $O $FT15 TAG=w15_ft_thread_$k /root/.venv-alm-ft/bin/python par_w15.py thread $k 5000 4 --lapse
    env $O $FT14 TAG=w14_ft_proc_$k /root/.venv-alm-ft/bin/python $W14 proc $k 5000 4 --lapse
    env $O $FT15 TAG=w15_ft_proc_$k /root/.venv-alm-ft/bin/python par_w15.py proc $k 5000 4 --lapse
  done
done
for k in 1 4; do
  env $O TAG=w14_gil_proc_$k /root/.venv-alm/bin/python $W14 proc $k 100 4 --lapse
  env $O TAG=w15_gil_proc_$k /root/.venv-alm/bin/python par_w15.py proc $k 100 4 --lapse
  env $O $FT14 TAG=w14_ft_thread_$k /root/.venv-alm-ft/bin/python $W14 thread $k 100 4 --lapse
  env $O $FT15 TAG=w15_ft_thread_$k /root/.venv-alm-ft/bin/python par_w15.py thread $k 100 4 --lapse
done
env $O $FT15 W14_TRIM=1 TAG=w15_ft_thread_4_gc /root/.venv-alm-ft/bin/python par_w15.py thread 4 5000 4 --lapse
env $O $FT15 TAG=w15_ft_thread_4_arena1 MALLOC_ARENA_MAX=1 /root/.venv-alm-ft/bin/python par_w15.py thread 4 5000 4 --lapse
'
