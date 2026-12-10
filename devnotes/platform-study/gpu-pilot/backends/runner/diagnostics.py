"""Diagnostics of the laptop benchmark (owner, 10 December): everything needed to interrogate the results afterwards
without rerunning.

  runs.jsonl     one record per command (also skipped and failed ones): what ran, how, every timed pass, start-up,
                 CPU and memory of the process tree, the machine state over its interval, flags;
  samples.csv    the machine state at 1 Hz (one light thread, and one `nvidia-smi -lms 1000` process for the GPU);
  drift.json     the calibration series;
  agreement.md   output agreement tables (platform against reference, loop against GPU, platform against platform,
                 recursive against loop, device-order DV01, the asset step);
  environment.json, DIAGNOSTICS.md.
Nothing written may name the person or the machine: home paths become ~, the host name "laptop", Windows user
folders <user>. A figure that cannot be measured is written as "not measured: <reason>", never left blank."""
import csv, getpass, glob, json, os, re, socket, statistics, subprocess, threading, time

import numpy as np

HOME = os.path.expanduser("~")
HOST = socket.gethostname()
try:
    USER = getpass.getuser()
except Exception:
    USER = ""


def scrub(s):
    """Remove the home path, the host name and user names from a string."""
    if not isinstance(s, str):
        return s
    if HOME and HOME != "/":
        s = s.replace(HOME, "~")
    if HOST and len(HOST) > 2 and HOST not in ("localhost",):
        s = re.sub(re.escape(HOST), "laptop", s, flags=re.I)
    s = re.sub(r"(/mnt/[a-z]/Users/)[^/\s\"']+", r"\1<user>", s)
    s = re.sub(r"([A-Za-z]:\\\\?Users\\\\?)[^\\\s\"']+", r"\1<user>", s)
    if USER and USER not in ("root", "user", "ubuntu") and len(USER) > 2:
        s = re.sub(r"\b" + re.escape(USER) + r"\b", "<user>", s)
    return s


def scrub_obj(o):
    return json.loads(scrub(json.dumps(o, default=str)))


def nm(reason):
    return f"not measured: {reason}"


def now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()) + "Z"


# ----------------------------------------------------------------------------------------------- records
class RunLog:
    """OUT/runs.jsonl: one record per command."""

    def __init__(self, out):
        self.path = os.path.join(out, "runs.jsonl")
        self.f = open(self.path, "a")
        self.lock = threading.Lock()

    def write(self, rec):
        with self.lock:
            self.f.write(json.dumps(scrub_obj(rec)) + "\n")
            self.f.flush()

    @staticmethod
    def read(out):
        p = os.path.join(out, "runs.jsonl")
        R = []
        if os.path.isfile(p):
            for ln in open(p):
                try:
                    R.append(json.loads(ln))
                except ValueError:
                    pass
        return R


def passes_of(r):
    """Every timed pass, the warm-up (or first pass) and the start-up (wall minus every pass) of a run's result."""
    runs = r.get("runs_s") if isinstance(r.get("runs_s"), list) else ([r["best_s"]] if r.get("best_s") else [])
    warm = r.get("warmup_s", r.get("first_run_s"))
    tot = sum(x for x in runs if isinstance(x, (int, float))) + (warm or 0.0)
    wall = r.get("wall_s")
    start = (wall - tot) if (isinstance(wall, (int, float)) and runs) else None
    return runs, warm, start


def run_record(ctx, r, cmd=None, env=None, pred=None, flags=None, sample=None):
    """The runs.jsonl record of one command from its result (the back end's JSON line plus the runner's fields)."""
    runs, warm, start = passes_of(r)
    raw = {k: v for k, v in r.items() if k not in ("stderr_tail", "check", "_key", "resumed", "rusage")}
    ru = r.get("rusage") or {}
    wall = r.get("wall_s")
    w = ctx.get("workers") or 1
    eff = (ru.get("user_s", 0) / wall / w) if (ru and wall) else None
    rec = dict(ctx)
    rec.update({
        "status": "timeout" if r.get("timeout") else ("ok" if r.get("ok") else "failed"),
        "command_line": cmd, "pilot_env": {k: v for k, v in (env or {}).items() if k.startswith("PILOT_")},
        "start": r.get("start"), "end": r.get("end"), "exit_code": r.get("exit_code"),
        "wall_s": wall, "passes_s": runs, "warmup_or_first_s": warm, "startup_s": start,
        "startup_note": "derived: wall minus the warm-up and every timed pass" if start is not None else None,
        "user_s": ru.get("user_s"), "sys_s": ru.get("sys_s"), "peak_rss_mb": ru.get("peak_rss_mb"),
        "cpu_efficiency": eff, "raw": raw, "stderr_tail": r.get("stderr_tail40"),
        "check": r.get("check"), "predicted_pass_s": pred, "machine": sample, "flags": flags or [],
        "resumed": bool(r.get("resumed"))})
    for k in ("transfer_s", "report_s", "chunk", "launches", "peak_device_mb", "kernel_s", "h2d_s", "d2h_s",
              "compile_s", "total_s", "pgo", "pgo_train_s", "cpu_target", "generate_s", "build_s", "book_order",
              "device_order", "warp_lane_use", "sort_s", "maths", "placement", "policies_computed",
              "threads_busy_best_run", "first_launch_s"):
        if k in r:
            rec[k] = r[k]
    return rec


# ----------------------------------------------------------------------------------------------- sampler
class Sampler:
    """Machine state at 1 Hz into samples.csv: load, free memory, CPU frequency and temperature where the kernel
    exposes them, and from one persistent `nvidia-smi -lms 1000`: GPU utilisation, memory, temperature, power, SM
    clock, throttle reasons."""
    F = ["t", "load1", "mem_avail_mb", "cpu_mhz", "cpu_temp_c", "gpu_util_pct", "gpu_mem_mb", "gpu_temp_c",
         "gpu_power_w", "gpu_sm_mhz", "gpu_throttle"]
    Q = "utilization.gpu,memory.used,temperature.gpu,power.draw,clocks.sm,clocks_throttle_reasons.active"

    def __init__(self, out, gpu=True):
        self.rows, self.gpu_line, self.stop = [], None, threading.Event()
        new = not os.path.isfile(os.path.join(out, "samples.csv"))
        self.f = open(os.path.join(out, "samples.csv"), "a", newline="")
        self.w = csv.writer(self.f, lineterminator="\n")
        if new:
            self.w.writerow(self.F)
        self.smi = None
        exe = "/usr/lib/wsl/lib/nvidia-smi" if os.path.exists("/usr/lib/wsl/lib/nvidia-smi") else "nvidia-smi"
        if gpu:
            try:
                self.smi = subprocess.Popen([exe, f"--query-gpu={self.Q}", "--format=csv,noheader,nounits",
                                             "-lms", "1000"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            text=True)
                threading.Thread(target=self._read_smi, daemon=True).start()
            except OSError:
                self.smi = None
        self.freq_files = glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq")
        self.temp_files = glob.glob("/sys/class/thermal/thermal_zone*/temp")
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def _read_smi(self):
        for ln in self.smi.stdout:
            self.gpu_line = ln.strip()

    @staticmethod
    def _f(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return None

    def _cpu_mhz(self):
        try:
            if self.freq_files:
                v = [int(open(f).read()) / 1000 for f in self.freq_files]
            else:
                v = [float(ln.split(":")[1]) for ln in open("/proc/cpuinfo") if ln.startswith("cpu MHz")]
            return round(sum(v) / len(v), 1) if v else None
        except (OSError, ValueError):
            return None

    def _temp(self):
        v = []
        for f in self.temp_files:
            try:
                v.append(int(open(f).read()) / 1000)
            except (OSError, ValueError):
                pass
        return max(v) if v else None

    def _loop(self):
        while not self.stop.is_set():
            try:
                la = float(open("/proc/loadavg").read().split()[0])
                mem = next((int(ln.split()[1]) / 1024 for ln in open("/proc/meminfo")
                            if ln.startswith("MemAvailable")), None)
            except (OSError, ValueError):
                la, mem = None, None
            g = (self.gpu_line or "").split(",")
            g = [x.strip() for x in g] + [None] * 6
            row = [round(time.time(), 1), la, round(mem) if mem else None, self._cpu_mhz(), self._temp(),
                   self._f(g[0]), self._f(g[1]), self._f(g[2]), self._f(g[3]), self._f(g[4]), g[5]]
            self.rows.append(row)
            self.w.writerow(row)
            self.f.flush()
            self.stop.wait(1.0)

    def summary(self, t0, t1):
        """min, mean, max of each numeric field over [t0, t1] (the nearest sample if the interval holds none)."""
        R = [r for r in self.rows if t0 - 0.5 <= r[0] <= t1 + 0.5]
        if not R and self.rows:
            R = [min(self.rows, key=lambda r: abs(r[0] - t0))]
        out = {}
        for i, k in enumerate(self.F[1:-1], 1):
            v = [r[i] for r in R if isinstance(r[i], (int, float))]
            out[k] = {"min": min(v), "mean": round(sum(v) / len(v), 2), "max": max(v)} if v else None
        th = sorted({r[-1] for r in R if r[-1] and r[-1] not in ("0x0000000000000000", "[N/A]", "N/A")})
        out["gpu_throttle_reasons"] = th or None
        out["samples"] = len(R)
        return out

    def baseline_gpu_mem(self):
        R = [r for r in self.rows[-3:] if isinstance(r[6], (int, float))]
        return min(r[6] for r in R) if R else None

    def close(self):
        self.stop.set()
        if self.smi:
            self.smi.terminate()


def other_gpu_processes():
    """Compute processes holding GPU memory before a GPU command (None where the driver does not list them)."""
    exe = "/usr/lib/wsl/lib/nvidia-smi" if os.path.exists("/usr/lib/wsl/lib/nvidia-smi") else "nvidia-smi"
    try:
        p = subprocess.run([exe, "--query-compute-apps=pid,used_memory", "--format=csv,noheader"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if p.returncode != 0:
        return None
    L = [ln for ln in p.stdout.splitlines() if ln.strip() and "No running" not in ln and "Not Supported" not in ln]
    return L


def load1():
    try:
        return float(open("/proc/loadavg").read().split()[0])
    except (OSError, ValueError):
        return None


# ----------------------------------------------------------------------------------------------- builds
SKIP_DIRS = {".toolchain", ".venv", "venv", ".julia", "depot", "packages", ".nuget", "node_modules", "_work",
             "results-cloud", "results", "tmp", "data", ".git", "__pycache__", "obj"}
SRC_EXT = (".cs", ".rs", ".jl", ".py", ".mojo", ".🔥", ".cpp", ".cc", ".c", ".h", ".hpp", ".cu", ".cuh", ".codon")


def build_artefacts(root, since):
    """Files under a back end's folder written by a build (modified after it started): generated source lines and
    the size of the other artefacts (binaries, PTX, object files). Heavy tool-chain folders are not walked."""
    lines, src_files, art_bytes, art_files = 0, 0, 0, 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith(".")]
        for f in files:
            p = os.path.join(d, f)
            try:
                st = os.stat(p)
            except OSError:
                continue
            if st.st_mtime < since - 1:
                continue
            if f.endswith(SRC_EXT):
                src_files += 1
                try:
                    lines += sum(1 for _ in open(p, errors="replace"))
                except OSError:
                    pass
            elif not f.endswith((".json", ".log", ".txt", ".md", ".bin", ".csv")):
                art_files += 1
                art_bytes += st.st_size
    return {"generated_source_files": src_files, "generated_source_lines": lines, "artefact_files": art_files,
            "artefact_mb": round(art_bytes / 2**20, 2)}


def du_mb(path):
    tot = 0
    for d, _, files in os.walk(path):
        for f in files:
            try:
                tot += os.lstat(os.path.join(d, f)).st_size
            except OSError:
                pass
    return round(tot / 2**20, 1)


# ----------------------------------------------------------------------------------------------- environment
def environment(out, back, rates_path):
    def sh(c, t=15):
        try:
            return subprocess.run(c, shell=True, capture_output=True, text=True, timeout=t).stdout.strip() or None
        except Exception:
            return None
    smi = "/usr/lib/wsl/lib/nvidia-smi" if os.path.exists("/usr/lib/wsl/lib/nvidia-smi") else "nvidia-smi"
    wslc = None
    for p in glob.glob("/mnt/c/Users/*/.wslconfig"):
        try:
            wslc = open(p, errors="replace").read()
        except OSError:
            pass
    power = None
    for p in glob.glob("/sys/class/power_supply/*/online"):
        try:
            power = {"mains_online": open(p).read().strip()}
        except OSError:
            pass
    e = {"cpu_model": sh("grep -m1 'model name' /proc/cpuinfo | cut -d: -f2"),
         "cores": sh("lscpu | awk -F: '/^Core\\(s\\) per socket/{c=$2} /^Socket\\(s\\)/{s=$2} END{print c*s}'"),
         "logical_processors": os.cpu_count(),
         "threads_per_core": sh("lscpu | grep 'Thread(s) per core' | awk '{print $NF}'"),
         "memory_gb": round(int(sh("grep MemTotal /proc/meminfo | awk '{print $2}'") or 0) / 2**20, 1),
         "kernel": os.uname().release, "os": sh("grep PRETTY_NAME /etc/os-release | cut -d= -f2"),
         "wsl_version": sh("wsl.exe --version 2>/dev/null | tr -d '\\000' | head -3") or nm("wsl.exe not reachable"),
         "windows_build": sh("cmd.exe /c ver 2>/dev/null | tr -d '\\r'") or nm("cmd.exe not reachable"),
         "wslconfig": wslc or nm(".wslconfig not readable from inside WSL"),
         "power_source": power or nm("not exposed inside WSL: the laptop session states it"),
         "power_mode": nm("not exposed inside WSL: the laptop session states it"),
         "gpu": sh(f"{smi} --query-gpu=name,driver_version,memory.total,vbios_version --format=csv,noheader"),
         "cuda_driver": sh(f"{smi} | grep -o 'CUDA Version: [0-9.]*'"),
         "gcc": sh("gcc --version | head -1"), "python3": sh("python3 --version"),
         "assembled": open(os.path.join(back, "ASSEMBLED.md")).read() if os.path.isfile(
             os.path.join(back, "ASSEMBLED.md")) else None,
         "rates_file": os.path.relpath(rates_path, back)}
    try:
        import shutil
        shutil.copy(rates_path, os.path.join(out, "rates-used.json"))
    except OSError:
        pass
    return scrub_obj(e)


# ----------------------------------------------------------------------------------------------- agreement
def compare(a, b):
    """Worst relative difference of two float64 arrays, where, and bit-identity."""
    a, b = np.asarray(a, dtype=np.float64).ravel(), np.asarray(b, dtype=np.float64).ravel()
    if a.size != b.size:
        return {"comparable": False, "why": f"{a.size} values against {b.size}"}
    d = np.abs(a - b)
    rel = d / np.maximum(np.abs(b), 1e-300)
    rel[(a == b)] = 0.0
    i = int(np.nanargmax(rel)) if rel.size else 0
    return {"comparable": True, "values": int(a.size), "bit_equal": int((a == b).sum()),
            "identical": bool((a == b).all()), "worst_rel": float(rel[i]) if rel.size else 0.0, "at": i,
            "worst_abs": float(np.nanmax(d)) if d.size else 0.0}


def where_single(s, i, kind):
    Q, T = s["quantities"], s["inputs"]["T"]
    if kind == "shipped":
        p, r = divmod(i, len(Q) * T)
        q, t = divmod(r, T)
        return f"{Q[q]['name'] if isinstance(Q[q], dict) else Q[q]} month {t} policy {p}"
    q, t = divmod(i, T)
    return f"{Q[q]['name'] if isinstance(Q[q], dict) else Q[q]} month {t}"


def fmt_cmp(c, s=None, kind=None):
    if not c:
        return "-"
    if not c.get("comparable"):
        return f"cannot compare: {c.get('why')}"
    if c["identical"]:
        return "bit-identical"
    loc = ""
    if s is not None and kind:
        try:
            loc = " at " + where_single(s, c["at"], kind)
        except Exception:
            loc = f" at value {c['at']}"
    return f"{c['worst_rel']:.2e}{loc} ({c['bit_equal']:,}/{c['values']:,} bit-equal)"


def _rd(p):
    return np.fromfile(p, "<f8") if os.path.isfile(p) else None


def agreement(out, platforms, models, sched, Refs):
    """Output agreement tables, from the outputs kept on disk (OUT/<platform>/tmp, recursive-out, asset-out)."""
    L = ["# Output agreement", "",
         "Worst relative difference |a - b| / |b| over all values, where it is, and how many values are bit-equal; "
         "`bit-identical` when every value is. Built from the output files the run keeps on disk.", ""]
    ref_dir = os.path.join(out, "reference-f64")
    for m in models:
        s = sched(m)
        nested = "levels" in s
        L += [f"## {m}", ""]
        books = ["shipped", "twins1050"] if nested else None
        files = s["check"].get("outputs", ["liability_pv.bin", "dv01.bin", "cs01.bin"]) if nested else None
        R = Refs(s) if not nested else None

        def outs(p, form, prec):
            return os.path.join(out, p, "tmp", m, f"{form}-{prec}")

        def single_files(d):
            fs = []
            for f in sorted(glob.glob(os.path.join(d, "*.bin"))):
                b = os.path.basename(f)
                if b == s["check"]["shipped_out"]:
                    fs.append(("shipped", b, "shipped"))
                elif b == s["check"]["timing_out"]:
                    fs.append(("timing", b, "totals"))
                elif b.startswith("totals_"):
                    fs.append((b[7:-4], b, "totals"))
            return fs
        # (a) each platform against the reference
        L += ["### (a) against the reference", "",
              "| platform | form | precision | book | file | agreement |", "|---|---|---|---|---|---|"]
        for p in platforms:
            for form in ("loop", "gpu"):
                for prec in ("f64", "f32"):
                    d = outs(p, form, prec)
                    if not os.path.isdir(d):
                        continue
                    if nested:
                        for b in books:
                            for f in files:
                                a, r = _rd(os.path.join(d, b, f)), _rd(os.path.join(ref_dir, m, b, f))
                                if a is None:
                                    continue
                                c = compare(a, r) if r is not None else None
                                L.append(f"| {p} | {form} | {prec} | {b} | {f} | "
                                         f"{fmt_cmp(c) if c else 'no reference output'} |")
                    else:
                        for b, f, kind in single_files(d):
                            a = _rd(os.path.join(d, f))
                            ref = R.shipped if b == "shipped" else R.timing if b == "timing" else R.totals(int(b))
                            L.append(f"| {p} | {form} | {prec} | {b} | {f} | "
                                     f"{fmt_cmp(compare(a, ref), s, kind)} |")
        # (b) loop against GPU
        L += ["", "### (b) loop against GPU, per platform", "",
              "| platform | precision | book | file | agreement |", "|---|---|---|---|---|"]
        for p in platforms:
            for prec in ("f64", "f32"):
                dl, dg = outs(p, "loop", prec), outs(p, "gpu", prec)
                if not (os.path.isdir(dl) and os.path.isdir(dg)):
                    continue
                if nested:
                    for b in books:
                        for f in files:
                            a, g = _rd(os.path.join(dl, b, f)), _rd(os.path.join(dg, b, f))
                            if a is not None and g is not None:
                                L.append(f"| {p} | {prec} | {b} | {f} | {fmt_cmp(compare(g, a))} |")
                else:
                    gl = dict((x[1], x) for x in single_files(dg))
                    for b, f, kind in single_files(dl):
                        if f in gl:
                            L.append(f"| {p} | {prec} | {b} | {f} | "
                                     f"{fmt_cmp(compare(_rd(os.path.join(dg, f)), _rd(os.path.join(dl, f))), s, kind)} |")
        # (c) platform against platform, f64
        L += ["", "### (c) platform against platform, f64 (row against column)", ""]
        for form in ("loop", "gpu"):
            b, f, kind = (("twins1050", "dv01.bin", None) if nested else ("shipped", s["check"]["shipped_out"],
                                                                          "shipped"))
            have = [(p, _rd(os.path.join(outs(p, form, "f64"), b, f) if nested else
                            os.path.join(outs(p, form, "f64"), f))) for p in platforms]
            have = [(p, x) for p, x in have if x is not None]
            if len(have) < 2:
                continue
            L += [f"{form}, {b}, {f}:", "", "| | " + " | ".join(p for p, _ in have) + " |",
                  "|---|" + "---|" * len(have)]
            for p, x in have:
                row = []
                for q, y in have:
                    c = compare(x, y)
                    row.append("=" if p == q else ("bit-identical" if c.get("identical") else
                                                   f"{c.get('worst_rel', float('nan')):.1e}" if c.get("comparable")
                                                   else "n/c"))
                L.append(f"| {p} | " + " | ".join(row) + " |")
            L.append("")
        # (d) recursive against loop, shipped book
        L += ["### (d) recursive against loop f64, shipped book", ""]
        for p in platforms:
            rd = os.path.join(out, p, "recursive-out", m)
            if not os.path.isdir(rd):
                continue
            ld = outs(p, "loop", "f64")
            if nested:
                ld = os.path.join(ld, "shipped")
            lf = files if nested else [s["check"]["shipped_out"]]
            for f in lf:
                a = _rd(os.path.join(rd, f))
                l_ = _rd(os.path.join(ld, f))
                if a is None:
                    cand = [x for x in glob.glob(os.path.join(rd, "*.bin")) if l_ is not None and
                            os.path.getsize(x) == l_.size * 8]
                    a = _rd(cand[0]) if len(cand) == 1 else None
                if a is None or l_ is None:
                    L.append(f"- {p} {f}: cannot align: " + ("no loop output (no loop form on this platform, or it "
                                                             "did not run)" if l_ is None else
                                                             "the recursive form writes no file of that name or "
                                                             "size"))
                else:
                    L.append(f"- {p} {f}: {fmt_cmp(compare(a, l_), None if nested else s, None if nested else 'shipped')}")
        L.append("")
    # asset
    A = [(p, os.path.join(out, p, "asset-out")) for p in platforms if os.path.isdir(os.path.join(out, p, "asset-out"))]
    if A:
        L += ["## asset step: platform against platform (row against column; asset_months.bin)", "",
              "| | " + " | ".join(p for p, _ in A) + " |", "|---|" + "---|" * len(A)]
        for p, d in A:
            row = []
            for q, e in A:
                x, y = _rd(os.path.join(d, "asset_months.bin")), _rd(os.path.join(e, "asset_months.bin"))
                c = compare(x, y) if (x is not None and y is not None) else None
                row.append("=" if p == q else "-" if not c else "bit-identical" if c.get("identical") else
                           f"{c.get('worst_rel', float('nan')):.1e}")
            L.append(f"| {p} | " + " | ".join(row) + " |")
        L += ["", "Against the reference: the checker's counts per platform are in the asset table of the summary.",
              ""]
    return "\n".join(L) + "\n"


# ----------------------------------------------------------------------------------------------- DIAGNOSTICS.md
def bit_check(x):
    """A back end's own sub-check that compares for bit-equality only: information, never a failure (owner)."""
    t = f"{x.get('what', '')} {x.get('detail', '')}".lower()
    return "bit-equal" in t or "bit-identical" in t or "bit equal" in t


def diagnostics_md(out, runs, drift, results, cloud_gate_dir=None):   # cloud_gate_dir: no longer used
    A = []

    def add(kind, what, ev):
        A.append((kind, what, ev))
    cell = lambda r: f"{r.get('platform')} {r.get('form')} {r.get('model')} {r.get('book') or ''} " \
                     f"x{r.get('workers') or ''} {r.get('precision') or ''}".replace("  ", " ")
    last = {}
    for r in runs:                       # a command retried on resume keeps its latest record only
        k = (r.get("platform"), r.get("kind"), r.get("form"), r.get("model"), r.get("book"), r.get("workers"),
             None if r.get("kind") == "data-prep" else r.get("precision"), r.get("extra"), r.get("process"),
             r.get("calibration") and (r.get("calibration"), r.get("start")))
        last[k] = r
    runs = list(last.values())
    timed = [r for r in runs if r.get("kind") in ("run", "calibration") and r.get("status") == "ok"]
    for r in runs:
        if r.get("status") in ("failed", "timeout"):
            add("failed", cell(r) + f" ({r.get('kind')})", f"exit {r.get('exit_code')}; " +
                str((r.get("raw") or {}).get("error"))[:200])
        if r.get("status") == "skipped":
            add("refused (build stamp)" if str(r.get("skip_reason", "")).startswith("refused") else "skipped",
                cell(r), r.get("skip_reason"))
    for r in timed:
        P = [x for x in (r.get("passes_s") or []) if isinstance(x, (int, float)) and x > 0]
        if len(P) >= 2 and (max(P) - min(P)) / min(P) > 0.10:
            add("pass spread > 10%", cell(r), f"passes {', '.join(f'{x:.4f}' for x in P)}")
        for f in r.get("flags") or []:
            mc = r.get("machine") or {}
            if f == "implicit build":
                add(f, cell(r), "the run reports building: " + "; ".join(map(str, (r.get("raw") or {}).get(
                    "implicit_build_evidence") or []))[:300])
                continue
            add(f, cell(r), f"1-minute load before it {mc.get('load1_before')}" +
                (f"; other GPU processes: {mc.get('other_gpu_processes')}" if mc.get("other_gpu_processes") else ""))
        if isinstance(r.get("startup_s"), (int, float)) and r["startup_s"] > 10:
            add("start-up > 10 s", cell(r), f"{r['startup_s']:.1f} s (wall {r.get('wall_s'):.1f} s)")
        pr, b = r.get("predicted_pass_s"), (r.get("raw") or {}).get("best_s") or r.get("best_s")
        if isinstance(pr, (int, float)) and isinstance(b, (int, float)) and pr > 0 and b > 0 and \
                max(pr / b, b / pr) > 2:
            add("prediction off > 2x", cell(r), f"predicted {pr:.3f} s, measured {b:.3f} s")
    # throttling: CPU frequency and GPU clock against the run's median
    def series(key):
        v = [((r.get("machine") or {}).get(key) or {}).get("mean") for r in timed]
        return [x for x in v if isinstance(x, (int, float))]
    for key, lab in (("cpu_mhz", "CPU frequency"), ("gpu_sm_mhz", "GPU SM clock")):
        v = series(key)
        if len(v) >= 3:
            med = statistics.median(v)
            for r in timed:
                x = ((r.get("machine") or {}).get(key) or {}).get("min")
                if isinstance(x, (int, float)) and med and x < 0.85 * med and (key != "gpu_sm_mhz" or r.get("form") == "gpu"):
                    add("throttled", cell(r), f"{lab} down to {x:.0f} MHz against the run's median {med:.0f}")
    # drift
    for lab, S in (drift or {}).items():
        v = [x["best_s"] for x in S if isinstance(x.get("best_s"), (int, float))]
        if len(v) >= 2 and (max(v) - min(v)) / min(v) > 0.05:
            add("drift > 5%", f"calibration {lab}", ", ".join(f"{x['when']}: {x['best_s']:.4f}" for x in S))
    # precision ratios
    for nm_, res in results.items():
        for pc in res.get("precision", []):
            for t, v in (pc.get("tests") or {}).items():
                if not isinstance(v, dict) or not isinstance(v.get("limit"), (int, float)) or not v["limit"]:
                    continue
                w = v.get("worst")
                if w is None:
                    w = next((v[k] for k in v if k.startswith("worst")), None)
                try:
                    ratio = float(w) / v["limit"]
                except (TypeError, ValueError):
                    continue
                if ratio > 0.8:
                    add("precision ratio > 0.8", f"{nm_} {pc['model']} {pc['part']} {pc['book']} {pc['precision']} "
                        f"vs {pc['against']}: {t}", f"{float(w):.3e} against {v['limit']:.1e} (ratio {ratio:.2f})")
    # cells more than 2x from the median of the other platforms
    cells = {}
    for r in timed:
        if r.get("kind") != "run" or r.get("extra"):
            continue
        b, n = (r.get("raw") or {}).get("best_s"), r.get("policies")
        if isinstance(b, (int, float)) and b > 0 and n:
            cells.setdefault((r.get("form"), r.get("model"), r.get("book"), r.get("workers"), r.get("precision")),
                             []).append((r.get("platform"), b / n))
    for k, v in cells.items():
        if len(v) >= 3:
            for p, x in v:
                o = [y for q, y in v if q != p]
                med = statistics.median(o)
                if med > 0 and max(x / med, med / x) > 2:
                    add("> 2x from the other platforms' median", f"{p} {' '.join(str(z) for z in k)}",
                        f"{x:.3e} s/policy against {med:.3e}")
    # 8-worker speed-up below 4x (loop f64: timing book on 1 against 100,000 on 8; recursive: same book)
    for nm_, res in results.items():
        for m in {c.get("model") for c in res.get("cases", [])}:
            one = [c for c in res.get("cases", []) if c.get("model") == m and c.get("part") == "loop" and
                   c.get("precision") == "f64" and c.get("workers") == 1 and c.get("book") != "shipped" and c.get("ok")]
            eight = [c for c in res.get("cases", []) if c.get("model") == m and c.get("part") == "loop" and
                     c.get("precision") == "f64" and c.get("workers") == 8 and c.get("book") != "shipped" and c.get("ok")]
            if one and eight:
                r1 = one[-1]["best_s"] / one[-1]["n"]
                r8 = max(eight, key=lambda c: c["n"])
                sp = r1 / (r8["best_s"] / r8["n"])
                if sp < 4:
                    add("8-worker speed-up < 4x", f"{nm_} loop f64 {m}", f"{sp:.2f}x (per-policy rates)")
        for m in {c.get("model") for c in res.get("recursive", [])}:
            x = {c.get("workers"): c for c in res.get("recursive", []) if c.get("model") == m and c.get("n") and
                 c.get("ok") and c.get("warm_run_s")}
            if 1 in x and 8 in x:
                sp = x[1]["warm_run_s"] / x[8]["warm_run_s"]
                if sp < 4:
                    add("8-worker speed-up < 4x", f"{nm_} recursive {m}", f"{sp:.2f}x")
        a = res.get("asset_summary")
        if a and a.get("flags"):
            for f in a["flags"]:
                add("asset", nm_, f)
    # outside tolerance (owner: summation order is free, correctness is by tolerance; bit-equality is information)
    for r in runs:
        ch = r.get("check") or {}
        if r.get("status") == "ok" and ch.get("pass") is False and not ch.get("float32"):
            add("outside tolerance", cell(r), "; ".join(map(str, ch.get("lines") or [])) [:300] or
                f"largest relative difference {ch.get('max_rel_diff')}, absolute {ch.get('max_abs_diff')}")
    for nm_, res in results.items():
        for pc in res.get("precision", []):
            if not pc.get("pass"):
                bad = [t for t, v in (pc.get("tests") or {}).items() if isinstance(v, dict) and v.get("pass") is False]
                add("outside tolerance", f"{nm_} precision test {pc['model']} {pc['part']} {pc['book']} "
                    f"{pc['precision']} vs {pc['against']}", ", ".join(bad) or str(pc.get("error"))[:200])
        for c in res.get("checks_cpu", []):
            for x in c.get("checks") or []:
                if x.get("ok") is False and not bit_check(x):
                    add("outside tolerance", f"{nm_} gpu-check-cpu {c.get('model')} {c.get('precision')}",
                        f"{x.get('what')}: {str(x.get('detail'))[:200]}")
    L = ["# Diagnostics", "", f"{len(A)} anomalies. Each with its evidence; the full records are in runs.jsonl "
         "(one per command), samples.csv (1 Hz) and drift.json.", ""]
    for kind in dict.fromkeys(k for k, _, _ in A):
        L += [f"## {kind}", ""] + [f"- {w}: {e}" for k, w, e in A if k == kind] + [""]
    if not A:
        L.append("None found.")
    return scrub("\n".join(L) + "\n")
