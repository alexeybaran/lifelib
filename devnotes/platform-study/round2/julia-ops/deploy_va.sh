#!/bin/bash
# Round 2: time to first result of a full SEC model (VA_US_SEC translated to Julia) in a fresh process, five ways.
# Usage: deploy_va.sh GENERATED_VA.jl BUILD_DIR      (Julia and its depot under /root/alm_build/platform-review/julia)
R=/root/alm_build/platform-review; JB=$R/julia/julia-1.13.4/bin/julia; export JULIA_DEPOT_PATH=$R/julia/depot
GEN=$1; OUT=$2; HERE=$(cd "$(dirname "$0")" && pwd)
t() { local s=$(date +%s.%N); "$@" > $OUT/last.out 2>&1; local rc=$?; local e=$(date +%s.%N); echo "$(echo "$e - $s" | bc) s (exit $rc): $(tail -1 $OUT/last.out | cut -c1-160)"; }
rm -rf $OUT/VaApp $OUT/env; mkdir -p $OUT/env; cp -r $HERE/VaApp $OUT/VaApp; cp $GEN $OUT/VaApp/src/generated.jl
echo "load average: $(cut -d' ' -f1-3 /proc/loadavg)"
echo "bare julia start:                       $(t $JB -e 1)"
echo "1 script (include generated file, run): $(t $JB -e "include(\"$GEN\"); function r(); p = Proj(); a = 0.0; for pt in 0:length(D_point_id.a)-1; reset!(p, pt); for t in 0:C_proj_len(p)-1; a += C_net_cf(p, t); end; end; a; end; println(r())")"
echo "1 script again:                         $(t $JB -e "include(\"$GEN\"); function r(); p = Proj(); a = 0.0; for pt in 0:length(D_point_id.a)-1; reset!(p, pt); for t in 0:C_proj_len(p)-1; a += C_net_cf(p, t); end; end; a; end; println(r())")"
echo "2 package, first use (precompiles):     $(t $JB --project=$OUT/env -e "using Pkg; Pkg.develop(path=\"$OUT/VaApp\"); using VaApp; println(VaApp.run_all())")"
echo "2 package, precompiled:                 $(t $JB --project=$OUT/env -e "using VaApp; println(VaApp.run_all())")"
echo "2 package, precompiled (again):         $(t $JB --project=$OUT/env -e "using VaApp; println(VaApp.run_all())")"
echo "3 building a system image:              $(t $JB --project=$R/julia/env -e "using PackageCompiler, Pkg; Pkg.activate(\"$OUT/env\"); create_sysimage([\"VaApp\"]; sysimage_path=\"$OUT/va_sys.so\")")"
ls -la $OUT/va_sys.so 2>/dev/null | awk '{print "   system image size: " $5/1e6 " MB"}'
echo "3 from the system image:                $(t $JB -J $OUT/va_sys.so --project=$OUT/env -e "using VaApp; println(VaApp.run_all())")"
echo "3 from the system image (again):        $(t $JB -J $OUT/va_sys.so --project=$OUT/env -e "using VaApp; println(VaApp.run_all())")"
export PATH=$R/julia/depot/bin:$PATH
echo "4 juliac --trim executable build:       $(cd $OUT && t juliac --output-exe va_exe --bundle $OUT/bundle --trim=safe --experimental $OUT/VaApp)"
ls -la $OUT/bundle/bin/va_exe 2>/dev/null | awk '{print "   executable size: " $5/1e6 " MB"}'; du -sh $OUT/bundle 2>/dev/null | awk '{print "   bundle size: " $1}'
echo "4 running the executable:               $(t $OUT/bundle/bin/va_exe)"
echo "4 running the executable (again):       $(t $OUT/bundle/bin/va_exe)"
echo "4 executable with no Julia on PATH, empty environment: $(t env -i $OUT/bundle/bin/va_exe)"
