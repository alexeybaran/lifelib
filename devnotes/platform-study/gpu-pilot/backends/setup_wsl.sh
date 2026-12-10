#!/usr/bin/env bash
# Set-up of the laptop benchmark inside WSL2 Ubuntu 24.04 (or any Ubuntu 24.04 with an NVIDIA GPU). Idempotent: a
# rerun skips what is in place. User space, except apt packages (as root no sudo is used; otherwise sudo is asked once).
#
#   bash backends/setup_wsl.sh [--platforms all|none|julia,rust,...] [--recursive all|none|julia,...,incumbent]
#                              [--no-apt] [--dry-run]
#
# Installs nothing NVIDIA into Linux: under WSL2 the Windows driver serves the GPU (libcuda in /usr/lib/wsl/lib).
# Steps:
#   1. apt: build tools, git, curl, unzip, xz, time, Python 3 with venv and headers;
#   2. backends/.venv: numpy and psutil, for the runner, the checkers and the precision test;
#   3. the toolkit repository (modelx-benchmark-toolkit, private: the owner's GitHub credentials), as sparse clones
#      beside lifelib (in the folder that holds lifelib, whatever the home folder is):
#        toolkit-base       branch pilot/base: Codon's tool chain (pilot-package/toolchains/codon), for the loop back end;
#        toolkit-kit        branch pilot/benchmark: the benchmark kit (benchmark/kit);
#        toolkit-recursive  the kit's run folder; src/ = the harmonised code at ref cac62ffa (eval/harmonised), sparse
#                           (pilot, pilot-package, eval), plus the ULSG and VA inputs as the kit's own source phase
#                           places them (from pilot/task-u-dotnet and pilot/task-v-dotnet);
#   4. the incumbent's three clones (modelx, modelx-cython, lifelib) placed at their pinned commits (its set-up fetches
#      50 commits of a branch that has since moved past lifelib's pin); Python 3.13 (uv, user space, if missing) and
#      toolkit-python beside lifelib (3.13 with numpy 2.5.3 and pandas 3.0.5, as the cloud's python3), first on PATH
#      for the recursive set-ups: Mojo's hash-pinned locks are the cp313 wheels, and the kit's tools import numpy;
#   Git asks for the private repository's credentials once (an in-memory credential cache for this script).
#   5. the recursive tool chains, as the kit does it: kit phases "machine setup" (`./run.sh setup` of each platform in
#      toolkit-recursive/src/pilot/<platform>; all = julia rust dotnet codon mojo incumbent);
#   6. each loop/GPU back end's own backends/<platform>/setup.sh, in turn (all = julia rust dotnet codon mojo cpp jax):
#        julia   Julia 1.13.4 and CUDA.jl 6.6.0 with pinned CUDA 13.0 artifacts (user space);
#        rust    rustup, Rust 1.97.0 and the pinned nightly-2026-11-20 with nvptx64 (user space);
#        dotnet  .NET SDK 10.0.405, ILGPU 1.5.3, libnvvm and libdevice from NVIDIA's nvidia-nvvm wheel;
#        codon   Codon 0.20.8 from toolkit-base (step 3), NVRTC from NVIDIA's wheel;
#        mojo    Mojo 1.2.0 and MAX 26.7.0 by pip into its own venv;
#        cpp     g++ and OpenMP; NVRTC and nvJitLink libraries from NVIDIA's wheels;
#        jax     jax[cuda13] 0.12.1 by pip (PILOT_JAX_CUDA=cuda12 if the driver refuses CUDA 13 wheels);
#   7. checks: nvidia-smi, the driver's libcuda, numpy, the kit's steps.
# Everything printed is also written to backends/results-laptop/setup.txt. A part that fails is reported and the rest
# goes on; the runner then records that platform's errors.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/../../../.." && pwd)"
BESIDE="$(dirname "$REPO")"
OUT="$HERE/results-laptop"; mkdir -p "$OUT"
LOG="$OUT/setup.txt"; : > "$LOG"
PLATFORMS="all"; RECURSIVE="all"; DRY=0; APT=1
URL="https://github.com/alexeybaran/modelx-benchmark-toolkit.git"
REF=cac62ffaca21f09b3815764fb4bd4c7c3d3231f7
TOOLKIT="$BESIDE/toolkit-base"; KITREPO="$BESIDE/toolkit-kit"; KITOUT="$BESIDE/toolkit-recursive"
while [ $# -gt 0 ]; do
  case "$1" in
    --platforms) PLATFORMS="$2"; shift 2;;
    --recursive) RECURSIVE="$2"; shift 2;;
    --no-apt) APT=0; shift;;
    --dry-run) DRY=1; shift;;
    *) echo "unknown argument $1"; exit 2;;
  esac
done
[ "$PLATFORMS" = all ] && PLATFORMS="julia,rust,dotnet,codon,mojo,cpp,jax"
[ "$RECURSIVE" = all ] && RECURSIVE="julia,rust,dotnet,codon,mojo,incumbent"
SUDO=""; [ "$(id -u)" = 0 ] || SUDO=sudo
# No usage telemetry from any tool chain (owner): the documented opt-outs, for the set-up and everything it starts.
#   Mojo/MAX: MODULAR_TELEMETRY_ENABLED=0 (named by the mojo binary itself) and MODULAR_CRASH_REPORTING_ENABLED=0 (the
#   crash_reporting.enabled key, by Modular's key-to-variable rule, as cache_dir <-> MODULAR_CACHE_DIR); without
#   them a Mojo build or run contacts telemetry.modular.com (seen in the cloud), with them it does not.
#   .NET: DOTNET_CLI_TELEMETRY_OPTOUT=1, DOTNET_NOLOGO=1. pip: PIP_DISABLE_PIP_VERSION_CHECK=1 (no self-update check).
export MODULAR_TELEMETRY_ENABLED=0 MODULAR_CRASH_REPORTING_ENABLED=0 DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 \
       PIP_DISABLE_PIP_VERSION_CHECK=1
export PATH="$HOME/.local/bin:$PATH"
log() { echo "$*" | tee -a "$LOG"; }
run() { log "+ $*"; if [ "$DRY" = 0 ]; then "$@" 2>&1 | tee -a "$LOG"; return "${PIPESTATUS[0]}"; fi; }
fail=0; failed=""; LOOPT=""

log "== GPU (from the Windows driver)"
if [ -x /usr/lib/wsl/lib/nvidia-smi ]; then SMI=/usr/lib/wsl/lib/nvidia-smi; else SMI="$(command -v nvidia-smi || true)"; fi
if [ -n "$SMI" ]; then run "$SMI" || fail=1; else log "nvidia-smi not found: WSL GPU support is missing (README-LAPTOP-WSL.md step 1)"; fail=1; fi
grep -qi microsoft /proc/version && log "running under WSL: $(uname -r)" || log "not WSL: $(uname -r)"
ls /usr/lib/wsl/lib/libcuda.so.1 >/dev/null 2>&1 && log "driver libcuda: /usr/lib/wsl/lib/libcuda.so.1" \
  || log "libcuda.so.1 not in /usr/lib/wsl/lib (GPU commands will fail)"

if [ "$APT" = 1 ]; then
  log "== apt packages"
  run $SUDO apt-get update -y
  run $SUDO apt-get install -y build-essential git curl unzip xz-utils ca-certificates gawk time python3 python3-venv \
      python3-dev pkg-config util-linux || fail=1
fi

log "== Python venv backends/.venv (runner, checkers, precision test)"
PY="$HERE/.venv/bin/python"
[ -x "$PY" ] || run python3 -m venv "$HERE/.venv" || fail=1
run "$PY" -m pip install -q --upgrade pip
run "$PY" -m pip install -q "numpy==2.5.3" "psutil" || fail=1

log "== toolkit: everything from the private repository, at the start ($BESIDE)"
# git asks for the owner's credentials once: an in-memory credential cache (git's own `cache` helper, 2 hours) for this
# script and everything it starts, set through the environment only (the global git configuration is not touched).
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=credential.helper GIT_CONFIG_VALUE_0="cache --timeout=7200"
# toolkit-base: Codon's tool chain (pilot-package/toolchains/codon) and model folders; backends/codon/setup.sh uses it
# through CODON_TOOLCHAIN_DIR (without it, Codon's set-up clones the private repository again, a second prompt).
if [[ ",$PLATFORMS," == *",codon,"* ]] && [ ! -d "$TOOLKIT/pilot-package/toolchains/codon" ]; then
  rm -rf "$TOOLKIT"
  run git clone -q --depth 1 --branch pilot/base --filter=blob:none --sparse "$URL" "$TOOLKIT" \
    && run git -C "$TOOLKIT" sparse-checkout set pilot-package/toolchains/codon pilot-package/models \
    || { log "ERROR: toolkit-base clone failed (the owner's GitHub credentials); Codon's set-up needs it"; fail=1
         failed="$failed toolkit-base"; }
fi
[ -d "$TOOLKIT/pilot-package/toolchains/codon" ] && export CODON_TOOLCHAIN_DIR="$TOOLKIT/pilot-package/toolchains/codon"
if [ "$RECURSIVE" != none ]; then
  if [ ! -f "$KITREPO/benchmark/kit/run_all.sh" ]; then
    rm -rf "$KITREPO"
    run git clone -q --depth 1 --branch pilot/benchmark --filter=blob:none --sparse "$URL" "$KITREPO" \
      && run git -C "$KITREPO" sparse-checkout set benchmark/kit \
      || { log "ERROR: toolkit-kit clone failed (the owner's GitHub credentials)"; fail=1; failed="$failed toolkit-kit"; }
  fi
  SRC="$KITOUT/src"
  if [ "$(git -C "$SRC" rev-parse HEAD 2>/dev/null)" != "$REF" ]; then
    rm -rf "$SRC"; mkdir -p "$SRC"
    # a new source: the kit's record of finished steps (set-ups, builds) no longer holds; set it aside
    [ -f "$KITOUT/steps.tsv" ] && mv "$KITOUT/steps.tsv" "$KITOUT/steps.tsv.$(date +%s).old"
    run git -C "$SRC" init -q && run git -C "$SRC" remote add origin "$URL" \
      && run git -C "$SRC" sparse-checkout set pilot pilot-package eval \
      && run git -C "$SRC" fetch -q --depth 1 --filter=blob:none origin "$REF" \
      && run git -C "$SRC" checkout -q FETCH_HEAD \
      || { log "ERROR: toolkit-recursive source at $REF failed"; fail=1; failed="$failed toolkit-src"; }
  fi
  # the ULSG and VA inputs, as the kit's source phase places them; each folder checked on its own, so a rerun
  # repairs a missing or empty one, and a fetch that brings nothing fails loudly
  for pair in "task-u-dotnet unseen-inputs" "task-v-dotnet va-inputs"; do
    set -- $pair
    d="$SRC/pilot-package/$2"
    [ -n "$(ls -A "$d" 2>/dev/null)" ] && { log "-- pilot-package/$2 in place"; continue; }
    rm -rf "$d"
    run git -C "$SRC" fetch -q --depth 1 --filter=blob:none origin "pilot/$1" \
      && { log "+ git archive FETCH_HEAD pilot-package/$2 | tar -x"; [ "$DRY" = 1 ] || \
           git -C "$SRC" archive FETCH_HEAD "pilot-package/$2" | tar -x -C "$SRC"; }
    if [ "$DRY" = 0 ] && [ -z "$(ls -A "$d" 2>/dev/null)" ]; then
      log "ERROR: pilot-package/$2 is missing or empty after fetching pilot/$1 (credentials?): rerun this script"
      fail=1; failed="$failed $2"
    fi
  done
  [ "$DRY" = 1 ] || git -C "$SRC" rev-parse HEAD > "$KITOUT/ref_commit.txt" 2>/dev/null   # the kit's source phase resumes

  # Python 3.13 for the recursive set-ups and tools. The cloud machine where they were proven has Python 3.13.18 as
  # python3, with numpy 2.5.3 and pandas 3.0.5: Mojo's set-up makes its venv with `python3 -m venv` and installs
  # hash-pinned locks whose wheels are the cp313 ones (pandas 3.0.5 sha256 4b11c36e...), so on Ubuntu 24.04's 3.12 pip
  # refuses them; Rust's tools/prep.py, Julia's and .NET's prep and the kit's checkers import numpy (and pandas) from
  # python3. So: Python 3.13 (uv, user space, if missing), an environment toolkit-python beside lifelib with those
  # two packages, first on PATH for the kit's set-up here, and for the benchmark run (README section 3). The
  # toolkit's locks and hash checks are not changed.
  if ! command -v python3.13 >/dev/null; then
    log "== Python 3.13 (uv, user space)"
    command -v uv >/dev/null || run sh -c "curl -LsSf https://astral.sh/uv/install.sh | sh" || fail=1
    run uv python install 3.13 || fail=1
    P313="$(uv python find 3.13 2>/dev/null)"
    [ -n "$P313" ] && run mkdir -p "$HOME/.local/bin" && run ln -sf "$P313" "$HOME/.local/bin/python3.13"
  fi
  command -v python3.13 >/dev/null && log "python3.13: $(python3.13 --version)" || { log "ERROR: python3.13 missing"; fail=1; }
  KITPY="$BESIDE/toolkit-python"
  if [ ! -x "$KITPY/bin/python3" ]; then
    run python3.13 -m venv "$KITPY" || { log "ERROR: toolkit-python venv failed"; fail=1; }
  fi
  run "$KITPY/bin/python3" -m pip install -q "numpy==2.5.3" "pandas==3.0.5" || fail=1
  export PATH="$KITPY/bin:$PATH"
  log "python3 for the recursive set-ups: $(command -v python3) ($(python3 --version 2>&1))"

  if [[ ",$RECURSIVE," == *",incumbent,"* ]] && [ -f "$SRC/pilot/incumbent/run.sh" ]; then
    # The incumbent's set-up clones modelx, modelx-cython and lifelib at pinned commits from one branch, fetching 50
    # commits; lifelib's pin is now further back than that on the moving branch, so its checkout fails. Wrapped
    # here (no change to the toolkit's code): each clone is placed at its pin beforehand, fetching deeper until the
    # pin is found; the kit's clone step then finds it in place and skips.
    log "== incumbent: its three clones at their pins"
    IRS="$SRC/pilot/incumbent/run.sh"
    BR="$(sed -n 's/^BRANCH=//p' "$IRS" | head -1)"; WK="$SRC/pilot/incumbent/_work/src"
    for nm in modelx modelx-cython lifelib; do
      pin="$(sed -n "s/^PIN_${nm//-/_}=//p" "$IRS" | head -1)"; d="$WK/$nm"
      [ -n "$pin" ] || continue
      [ "$(git -C "$d" rev-parse --short=7 HEAD 2>/dev/null)" = "$pin" ] && { log "-- $nm at $pin"; continue; }
      [ -d "$d/.git" ] || run env GIT_LFS_SKIP_SMUDGE=1 git clone -q --depth 1 --single-branch -b "$BR" \
          "https://github.com/alexeybaran/$nm" "$d"
      for depth in 50 200 1000 5000; do
        git -C "$d" cat-file -e "$pin^{commit}" 2>/dev/null && break
        run git -C "$d" fetch -q --depth "$depth" origin "$BR"
      done
      run env GIT_LFS_SKIP_SMUDGE=1 git -C "$d" checkout -q "$pin" && log "-- $nm at $pin" \
        || { log "-- $nm: pin $pin not found"; fail=1; }
    done
  fi

  log "== recursive tool chains: kit phases machine setup (${RECURSIVE//,/ })"
  if [ -f "$KITREPO/benchmark/kit/run_all.sh" ]; then
    t0=$(date +%s)
    log "+ ONLY='${RECURSIVE//,/ }' PHASES='machine setup' bash $KITREPO/benchmark/kit/run_all.sh $REF $KITOUT"
    if [ "$DRY" = 0 ]; then
      ONLY="${RECURSIVE//,/ }" PHASES="machine setup" bash "$KITREPO/benchmark/kit/run_all.sh" "$REF" "$KITOUT" 2>&1 | tee -a "$LOG"
    fi
    for p in ${RECURSIVE//,/ }; do
      if grep -qP "\t$p\tsetup_main\t0\t" "$KITOUT/steps.tsv" 2>/dev/null; then log "-- recursive $p: set up"
      else log "-- recursive $p: setup FAILED (see $KITOUT/setup/$p)"; fail=1; failed="$failed recursive-$p"; fi
    done
    log "recursive set-up: $(( $(date +%s) - t0 )) s"
  fi
fi

log "== loop and GPU back ends: their own set-up"
for p in ${PLATFORMS//,/ }; do
  [ "$p" = none ] && break
  d="$HERE/$p"
  if [ -f "$d/setup.sh" ]; then
    log "-- $p: setup.sh"
    t0=$(date +%s)
    if (cd "$d" && run bash ./setup.sh); then log "-- $p: ok ($(( $(date +%s) - t0 )) s)"; LOOPT="$LOOPT $p:$(( $(date +%s) - t0 )):ok"
    else log "-- $p: setup.sh FAILED ($(( $(date +%s) - t0 )) s); the run goes on, that platform will report errors"
         LOOPT="$LOOPT $p:$(( $(date +%s) - t0 )):failed"
         fail=1; failed="$failed $p"; fi
  else
    log "-- $p: no setup.sh"; fail=1; failed="$failed $p"
  fi
done

log "== setup.json: install time and disk space per tool chain"
[ "$DRY" = 1 ] || python3 - "$OUT/setup.json" "$HERE" "$KITOUT" "$LOOPT" <<'PYEOF'
import json, os, sys
out, here, kitout, loopt = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
def du(p):
    t = 0
    for d, _, fs in os.walk(p):
        for f in fs:
            try: t += os.lstat(os.path.join(d, f)).st_size
            except OSError: pass
    return round(t / 2**20, 1)
old = json.load(open(out)) if os.path.isfile(out) else {"parts": []}
parts = {(x["part"], x["platform"]): x for x in old.get("parts", [])}
for x in loopt.split():
    p, sec, res = x.split(":")
    parts[("loop/GPU back end", p)] = {"part": "loop/GPU back end", "platform": p, "wall_s": int(sec),
                                       "disk_mb": du(os.path.join(here, p)), "result": res}
st = os.path.join(kitout, "steps.tsv")
if os.path.isfile(st):
    for ln in open(st).read().splitlines()[1:]:
        f = ln.split("\t")
        if len(f) >= 5 and f[2] == "setup_main":
            parts[("recursive (kit set-up)", f[1])] = {"part": "recursive (kit set-up)", "platform": f[1],
                "wall_s": float(f[4]), "disk_mb": du(os.path.join(kitout, "src", "pilot", f[1])),
                "result": "ok" if f[3] == "0" else "failed"}
json.dump({"parts": list(parts.values()), "note": "disk: the platform's folder with its tool chain where it "
           "installs it there; tool chains installed elsewhere (rustup and dotnet in the home folder, uv's Python) "
           "are not counted"}, open(out, "w"), indent=1)
PYEOF

log "== checks"
run "$PY" -c "import numpy; print('numpy', numpy.__version__)"
run git --version; run gcc --version
log "== next"
log "$PY backends/runner/run_platforms.py --predict --stage full     # predicted minutes"
log "$PY backends/runner/run_platforms.py --stage quick              # then --stage full"
[ "$fail" = 0 ] && log "set-up: OK" || log "set-up: finished WITH PROBLEMS:$failed (see above)"
exit "$fail"
