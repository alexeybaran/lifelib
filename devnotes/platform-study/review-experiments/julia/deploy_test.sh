#!/bin/bash
# Review experiment: Julia time-to-first-result four ways. Usage: deploy_test.sh JULIA_DIR BUILD_DIR
JB=$1/julia-1.13.4/bin/julia; export JULIA_DEPOT_PATH=$1/depot; OUT=$2; HERE=$(cd "$(dirname "$0")" && pwd)
t() { local s=$(date +%s.%N); "$@" > $OUT/last.out 2>&1; local rc=$?; local e=$(date +%s.%N); echo "$(echo "$e - $s" | bc) s (exit $rc): $(tail -1 $OUT/last.out | cut -c1-150)"; }
mkdir -p $OUT/env && cp $HERE/LiabApp/Project.toml $OUT/ 2>/dev/null
echo "bare julia start:                 $(t $JB -e 1)"
echo "1 script (include sources, run):  $(t $JB -e "include(\"$HERE/common.jl\"); include(\"$HERE/relmodel.jl\"); include(\"$HERE/liab_rel.jl\"); b = liab_inputs(1000); r = make_inputs(1000, 4, 600).rates; println(sum(liab_fused(600; av0=b.av0, guar=b.guar, sc0=b.sc0, qx=b.qx, lapse0=b.lapse0, rate=x).pv_cf[end] for x in r))")"
echo "2 package, first use (precompiles): $(t $JB --project=$OUT/env -e "using Pkg; Pkg.develop(path=\"$HERE/LiabApp\"); using LiabApp; println(LiabApp.run(1000, 4, 600))")"
echo "2 package, precompiled:           $(t $JB --project=$OUT/env -e "using LiabApp; println(LiabApp.run(1000, 4, 600))")"
echo "2 package, precompiled (again):   $(t $JB --project=$OUT/env -e "using LiabApp; println(LiabApp.run(1000, 4, 600))")"
echo "3 building a system image:        $(t $JB --project=$1/env -e "using PackageCompiler, Pkg; Pkg.activate(\"$OUT/env\"); create_sysimage([\"LiabApp\"]; sysimage_path=\"$OUT/liab_sys.so\", precompile_execution_file=nothing)")"
ls -la $OUT/liab_sys.so 2>/dev/null | awk '{print "   system image size: " $5/1e6 " MB"}'
echo "3 from the system image:          $(t $JB -J $OUT/liab_sys.so --project=$OUT/env -e "using LiabApp; println(LiabApp.run(1000, 4, 600))")"
echo "4 installing JuliaC:              $(t $JB -e 'using Pkg; Pkg.Apps.add("JuliaC")')"
export PATH=$1/depot/bin:$PATH
echo "4 juliac --trim executable build: $(cd $OUT && t juliac --output-exe liab_exe --bundle $OUT/bundle --trim=safe --experimental $HERE/LiabApp)"
ls -la $OUT/bundle/bin/liab_exe 2>/dev/null | awk '{print "   executable size: " $5/1e6 " MB"}'; du -sh $OUT/bundle 2>/dev/null | awk '{print "   bundle size: " $1}'
echo "4 running the executable:         $(t $OUT/bundle/bin/liab_exe 1000 4 600)"
echo "4 running the executable (again): $(t $OUT/bundle/bin/liab_exe 1000 4 600)"
