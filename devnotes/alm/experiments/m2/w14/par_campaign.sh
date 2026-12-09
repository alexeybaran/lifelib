#!/bin/sh
# W14 parallel scaling under quiet-run: whole valuations (4 copies of A's 5 stresses + lapse = 24)
# by 1, 2, 4 workers; processes and threads; GIL build and free-threaded 3.14t; 3 repeats; unpinned.
cd "$(dirname "$0")"
export MALLOC_MMAP_THRESHOLD_=131072
exec /home/user/alm_build/quiet-run sh -c '
FT="W14_BUILD=/root/alm_build/m2/w14/b_O3_ft W14_LIAB=/root/alm_build/m2/w14/liab_O3_ft ALM_KERN17=/root/alm_build/m2/w14/kern17_ft ALM_NATIVE=/root/alm_build/m2/w14/native_ft ALMCORE_PATH=/root/alm_build/core1/pkg314t"
for r in 1 2 3; do
  for k in 1 2 4; do
    env TAG=gil_proc_$k /root/.venv-alm/bin/python par_w14.py proc $k 5000 4 --lapse
    env TAG=gil_thread_$k /root/.venv-alm/bin/python par_w14.py thread $k 5000 4 --lapse
    env $FT TAG=ft_thread_$k /root/.venv-alm-ft/bin/python -X gil=0 par_w14.py thread $k 5000 4 --lapse
    env $FT TAG=ft_proc_$k /root/.venv-alm-ft/bin/python -X gil=0 par_w14.py proc $k 5000 4 --lapse
  done
done
for k in 1 4; do
  env TAG=gil_proc_$k /root/.venv-alm/bin/python par_w14.py proc $k 100 4 --lapse
  env $FT TAG=ft_thread_$k /root/.venv-alm-ft/bin/python -X gil=0 par_w14.py thread $k 100 4 --lapse
done
env $FT TAG=ft_thread_4_nogilflag /root/.venv-alm-ft/bin/python par_w14.py thread 4 5000 4 --lapse
'
