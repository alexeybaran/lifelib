#!/bin/bash
# Round 2: can a pinned set of old package versions still be installed and run today with an old Julia?
# Julia 1.9.4 (released November 2023, official binary, SHA-256 checked) in a fresh depot; direct packages pinned at
# versions released by December 2023 (JuMP 1.17.0, HiGHS 1.7.5 with its binary HiGHS_jll, ForwardDiff 0.10.36,
# MortalityTables 2.4.0). Then the Manifest.toml that results is instantiated again in a second, empty depot,
# as a later reproduction of a recorded run would do, and a small LP is solved in both.
# Limit: the transitive dependencies were resolved today from today's registry (within the old versions' bounds);
# a Manifest actually written in 2023 was not available offline. Usage: old_manifest.sh
R2=/root/alm_build/platform-review2; J=$R2/julia-old/julia-1.9.4/bin/julia; W=$R2/julia-old/work; rm -rf $W; mkdir -p $W/env1 $W/env2
cat > $W/lp.jl <<'EOF'
using JuMP, HiGHS, ForwardDiff, MortalityTables
m = Model(HiGHS.Optimizer); set_silent(m)
@variable(m, 0 <= x[1:3] <= 1); @constraint(m, sum(x) == 1); @objective(m, Max, 0.03x[1] + 0.05x[2] + 0.04x[3] - 0.01x[2])
optimize!(m)
println("julia ", VERSION, ": LP status ", termination_status(m), ", objective ", objective_value(m), ", d/dx exp(2x) at 0.5 = ", ForwardDiff.derivative(x -> exp(2x), 0.5))
EOF
t() { local s=$(date +%s.%N); "$@" > $W/last.out 2>&1; local rc=$?; local e=$(date +%s.%N); echo "  $(echo "$e - $s" | bc) s (exit $rc): $(tail -1 $W/last.out | cut -c1-200)"; }
echo "1 resolve and install the pinned 2023 versions (fresh depot 1):"
JULIA_DEPOT_PATH=$W/depot1 t $J --project=$W/env1 -e 'using Pkg; Pkg.add([PackageSpec(name="JuMP", version="1.17.0"), PackageSpec(name="HiGHS", version="1.7.5"), PackageSpec(name="ForwardDiff", version="0.10.36"), PackageSpec(name="MortalityTables", version="2.4.0")]); Pkg.status()'
grep -c '^\[\[deps' $W/env1/Manifest.toml | sed 's/^/  packages in the Manifest: /'; grep -c 'git-tree-sha1' $W/env1/Manifest.toml | sed 's/^/  with a content hash: /'
grep -A3 'deps.HiGHS_jll\|deps.JuMP\]\|deps.MathOptInterface\]' $W/env1/Manifest.toml | grep 'version' | tr '\n' ' ' | sed 's/^/  resolved: /'; echo
echo "2 run in depot 1:"; JULIA_DEPOT_PATH=$W/depot1 t $J --project=$W/env1 $W/lp.jl
echo "3 instantiate the same Manifest.toml in an empty depot 2 (no resolution: versions and hashes from the file):"
cp $W/env1/Project.toml $W/env1/Manifest.toml $W/env2/
JULIA_DEPOT_PATH=$W/depot2 t $J --project=$W/env2 -e 'using Pkg; Pkg.instantiate(); Pkg.status()'
echo "4 run in depot 2:"; JULIA_DEPOT_PATH=$W/depot2 t $J --project=$W/env2 $W/lp.jl
echo "5 the same Manifest under today's Julia (1.13.4):"; JULIA_DEPOT_PATH=$W/depot3 t /root/alm_build/platform-review/julia/julia-1.13.4/bin/julia --project=$W/env2 $W/lp.jl
du -sh $W/depot1 | sed 's/^/  depot size: /'
