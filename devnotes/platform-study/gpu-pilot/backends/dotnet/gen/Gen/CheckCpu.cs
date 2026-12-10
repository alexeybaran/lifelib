// Gen check-cpu MODEL PREC OUT HERE: assembles `gpu-check-cpu`'s JSON (BACKEND-TASK section 5) from
//   OUT/acc.json  the C# part (Backend.dll gpu-check-cpu): PTX for sm_86 and the kernels on ILGPU's CPU accelerator
//                 (shipped book and a 256-policy book, outputs in OUT/acc/)
//   OUT/emu/      the same generated model text compiled for the CPU and summed in the kernels' order (gpu-order)
// and adds: accelerator = emulation bit for bit; the existing checker on the emulation's shipped and timing outputs;
// the precision test of f32/mixed against this back end's own f64; ptxas (NVIDIA's nvidia-cuda-nvcc wheel, fetched
// by setup.sh) on the PTX: registers, stack, spills. The only Python it runs is the evaluator's checkers and
// precision_check.py (PILOT_PYTHON, default python3).
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;

public static class CheckCpu
{
    static (int rc, string text) Run(string exe, params string[] args)
    {
        var psi = new ProcessStartInfo(exe) { RedirectStandardOutput = true, RedirectStandardError = true };
        foreach (var x in args) psi.ArgumentList.Add(x);
        using var p = Process.Start(psi)!;
        var so = p.StandardOutput.ReadToEndAsync(); var se = p.StandardError.ReadToEndAsync();
        p.WaitForExit();
        return (p.ExitCode, so.Result + se.Result);
    }

    // accelerator against emulation: floating values within a tolerance (f64 build: the checkers' abs 1e-6 + rel 1e-10;
    // f32 build: abs 1e-6 + rel 1e-5, the precision test's tightest limit), bit-equality reported as information;
    // integer files (discrete cells) identical
    static (bool? ok, string det) Cmp(string a, string b, bool f64, string prec = "f64")
    {
        if (!File.Exists(a) || !File.Exists(b)) return (null, "missing file");
        var x = MemoryMarshal.Cast<byte, long>(File.ReadAllBytes(a)).ToArray();
        var y = MemoryMarshal.Cast<byte, long>(File.ReadAllBytes(b)).ToArray();
        if (x.Length != y.Length) return (false, $"lengths {x.Length} {y.Length}");
        double at = 1e-6, rt = prec == "f64" ? 1e-10 : 1e-5;
        long eq = 0, within = 0; double md = 0, mr = 0;
        for (int i = 0; i < x.Length; i++)
        {
            if (x[i] == y[i]) { eq++; within++; continue; }
            if (!f64) { double di = Math.Abs((double)x[i] - y[i]); if (!(di <= md)) md = di; continue; }
            double u = BitConverter.Int64BitsToDouble(x[i]), v = BitConverter.Int64BitsToDouble(y[i]);
            double d = Math.Abs(u - v);
            if (d <= at + rt * Math.Abs(v)) within++;
            if (!(d <= md)) md = d;
            double r = d / Math.Max(Math.Abs(v), 1e-300); if (!(r <= mr)) mr = r;
        }
        bool ok = f64 ? within == x.Length : eq == x.Length;
        return (ok, f64 ? $"{within} of {x.Length} within abs {at:0e0} + rel {rt:0e0}; {eq} bit-equal (information); max abs difference {md:0.000e+00}, max relative {mr:0.000e+00}"
                        : $"{eq} of {x.Length} identical, max abs difference {md:0.000e+00}");
    }

    // DV01 (a nested item level): the kernels on the CPU accelerator (shipped book, OUT/acc) against the CPU loop
    // form's shipped outputs (OUT/emu), the checker on the accelerator's outputs, the precision test against the
    // f64 accelerator outputs, ptxas on the four kernels
    static int Levels(JsonElement S, string m, string prec, string outDir, string here, string bk, string py, JsonObject acc, JsonArray checks, Action<string, bool?, string> Add)
    {
        string accd = Path.Combine(outDir, "acc"), emu = Path.Combine(outDir, "emu");
        foreach (var f in new[] { "liability_pv.bin", "dv01.bin", "cs01.bin" })
        {
            var (ok, det) = Cmp(Path.Combine(accd, f), Path.Combine(emu, f), true, prec);
            Add($"CPU accelerator (the ILGPU kernels) against the CPU loop form, within tolerance: shipped {f}" + (f == "cs01.bin" ? " (information: the cash flows are summed in block order on the device)" : ""), f == "cs01.bin" ? null : ok, det);
        }
        var chk = S.GetProperty("check");
        string cdir = Path.GetFullPath(Path.Combine(bk, "schedule", chk.GetProperty("inputs_dir").GetString()!));
        string script = Path.GetFullPath(Path.Combine(bk, "schedule", chk.GetProperty("script").GetString()!));
        var (rc, txt) = Run(py, script, "shipped", accd, cdir);
        Add($"existing checker {Path.GetFileName(script)} shipped on the CPU accelerator's outputs ({prec})" + (prec == "f64" ? "" : ": information only"),
            prec == "f64" ? rc == 0 && txt.Contains("PASS") : null, string.Join(" | ", txt.Trim().Split('\n').Where(l => l.Contains(".bin") || l.Contains("PASS") || l.Contains("FAIL")).TakeLast(5)));
        string ptest = null;
        if (prec != "f64")
        {
            string refd = Path.Combine(Path.GetDirectoryName(Path.GetDirectoryName(Path.GetFullPath(outDir)))!, "gpu-f64", "check", "acc");
            var (rc2, t2) = Run(py, Path.Combine(bk, "precision", "precision_check.py"), m, refd, accd);
            ptest = rc2 == 0 ? "PASS" : "FAIL";
            Add($"precision test precision_check.py {m} f64 {prec} (shipped book, CPU accelerator)", rc2 == 0, t2.Trim());
            File.WriteAllText(Path.Combine(outDir, $"precision_{prec}.txt"), t2.Trim() + "\n");
        }
        var ptxas = Directory.Exists(Path.Combine(here, ".toolchain", "nvcc"))
            ? Directory.GetFiles(Path.Combine(here, ".toolchain", "nvcc"), "ptxas", SearchOption.AllDirectories).FirstOrDefault() : null;
        if (ptxas != null)
            foreach (var k in new[] { "PolicyKernel", "ItemKernel", "ReduceKernel", "PriceKernel" })
            {
                var (rc3, t3) = Run(ptxas, "-arch=sm_86", "-v", Path.Combine(outDir, "ptx", k + ".ptx"), "-o", Path.Combine(outDir, "ptx", k + ".cubin"));
                var mm = Regex.Match(t3, @"Function properties for Kernel_\w+\n\s*(\d+) bytes stack frame, (\d+) bytes spill stores, (\d+) bytes spill loads");
                var rg = Regex.Match(t3, @"Compiling entry function 'Kernel_\w+'[\s\S]*?Used (\d+) registers");
                Add($"{k}.ptx assembled for sm_86 by ptxas", rc3 == 0, rc3 == 0 ? $"{(rg.Success ? rg.Groups[1].Value : "?")} registers, " + (mm.Success ? $"stack {mm.Groups[1].Value} B, spill stores {mm.Groups[2].Value} B" : "") : t3[^Math.Min(400, t3.Length)..]);
            }
        var core = checks.Where(c => !c!["what"]!.GetValue<string>().StartsWith("precision test")).ToList();
        bool all = core.All(c => c!["ok"] is not JsonValue v || !v.TryGetValue<bool>(out var b) || b);
        var o = new JsonObject { ["platform"] = "dotnet", ["command"] = "gpu-check-cpu", ["model"] = m, ["ok"] = all, ["precision_test"] = ptest,
            ["error"] = all ? null : "a check failed", ["precision"] = prec, ["route"] = acc["route"]?.GetValue<string>(), ["checks"] = checks.DeepClone(),
            ["note"] = "No GPU execution was done in the cloud", ["toolchain"] = acc["toolchain"]?.GetValue<string>() };
        o["ptx_switches"] = acc["ptx_switches"]?.DeepClone(); o["ptx_f64"] = acc["ptx_f64"]?.DeepClone();     // PtxCount.cs
        Console.WriteLine(o.ToJsonString());
        return 0;
    }

    public static int Run(string[] a)
    {
        string m = a[0], prec = a[1], outDir = a[2], here = a[3];
        string bk = Path.GetDirectoryName(Path.GetFullPath(here))!;
        string py = Environment.GetEnvironmentVariable("PILOT_PYTHON") is string pp && pp.Length > 0 ? pp : "python3";
        var S = JsonDocument.Parse(File.ReadAllText(Path.Combine(bk, "schedule", m + ".json"))).RootElement;
        string IN = Path.GetFullPath(Path.Combine(bk, "schedule", S.GetProperty("inputs").GetProperty("dir").GetString()!));
        var lines = File.ReadAllText(Path.Combine(outDir, "acc.json")).Trim().Split('\n');
        var acc = JsonNode.Parse(lines[^1])!.AsObject();
        var checks = acc["checks"]?.AsArray() ?? new JsonArray();
        void Add(string what, bool? ok, string det) => checks.Add(new JsonObject { ["what"] = what, ["ok"] = ok, ["detail"] = det });
        string emu = Path.Combine(outDir, "emu");
        var chk = S.GetProperty("check");
        if (S.TryGetProperty("levels", out _)) return Levels(S, m, prec, outDir, here, bk, py, acc, checks, Add);
        string so = chk.GetProperty("shipped_out").GetString()!;
        // 1. the kernels on the CPU accelerator against the emulation, within tolerance. The device sums its book sorted by
        // horizon and the emulation in book order: per-policy results decide; the 256-policy totals decide in f64 and are
        // information in f32 (float32 block sums in another order; the precision test decides there)
        foreach (var (f, f64, what) in new[] { (so, true, "shipped per-policy results"), ("discrete_shipped.bin", false, "shipped discrete cells"),
                                              ("totals_256.bin", true, "256-policy book totals (2 blocks; device order sorted by horizon)") })
        {
            var (ok, det) = Cmp(Path.Combine(outDir, "acc", f), Path.Combine(emu, f), f64, prec);
            bool info = f == "totals_256.bin" && prec != "f64";
            Add($"CPU accelerator (the ILGPU kernels) against the CPU emulation of the kernels, within tolerance: {what}" + (info ? " (information in f32: float32 block sums in another order; the precision test decides)" : ""), info ? null : ok, det);
        }
        // 2. the existing checker on the emulation's outputs (decisive in f64; information in f32/mixed)
        string script = Path.Combine(IN, chk.GetProperty("script").GetString()!);
        foreach (var kind in new[] { "shipped", "timing" })
        {
            var (rc, txt) = Run(py, script, kind, emu, IN);
            var ls = txt.Split('\n').Where(l => l.Contains("bit-equal") && l.Contains(".bin")).ToList();
            var last = txt.Trim().Split('\n')[^1];
            bool ok = rc == 0 && txt.Contains("PASS");
            Add($"existing checker {chk.GetProperty("script").GetString()} {kind}, GPU-order outputs ({prec})" +
                (prec == "f64" ? "" : ": information only (its tolerance is float64's; the precision test decides)"),
                prec == "f64" ? ok : null, string.Join(" | ", ls.Append(last)) is var j && j.Length > 600 ? j[^600..] : string.Join(" | ", ls.Append(last)));
        }
        // 3. float32 against float64 per policy, and the precision test against this back end's own f64
        string ptest = null;
        if (prec != "f64")
        {
            string refd = Path.Combine(Path.GetDirectoryName(Path.GetDirectoryName(Path.GetFullPath(outDir)))!, "gpu-f64", "check", "emu");
            if (File.Exists(Path.Combine(refd, so)))
            {
                var x = MemoryMarshal.Cast<byte, double>(File.ReadAllBytes(Path.Combine(emu, so))).ToArray();
                var y = MemoryMarshal.Cast<byte, double>(File.ReadAllBytes(Path.Combine(refd, so))).ToArray();
                int P = S.GetProperty("inputs").GetProperty("points").GetInt32(), T = S.GetProperty("inputs").GetProperty("T").GetInt32(), Q = S.GetProperty("quantities").GetArrayLength();
                double worst = 0;
                for (int p = 0; p < P; p++) for (int q = 0; q < Q; q++)
                {
                    double sc = 0; for (int t = 0; t < T; t++) sc = Math.Max(sc, Math.Abs(y[(p * Q + q) * T + t]));
                    sc = Math.Max(sc, 1e-300);
                    for (int t = 0; t < T; t++) worst = Math.Max(worst, Math.Abs(x[(p * Q + q) * T + t] - y[(p * Q + q) * T + t]) / sc);
                }
                Add($"{prec} against own f64, shipped book per policy: largest |diff| / the policy's largest |value| of the quantity", null, worst.ToString("0.000e+00"));
                var (rc, txt) = Run(py, Path.Combine(bk, "precision", "precision_check.py"), m, refd, emu);
                ptest = rc == 0 ? "PASS" : "FAIL";
                Add($"precision test precision_check.py {m} f64 {prec} (GPU-order outputs on the CPU)", rc == 0, txt.Trim().Length > 1500 ? txt.Trim()[^1500..] : txt.Trim());
                File.WriteAllText(Path.Combine(outDir, $"precision_{prec}.txt"), txt.Trim() + "\n");
            }
            else Add("precision test", null, $"no f64 outputs at {refd}: run ./run.sh gpu-check-cpu {m} f64 first");
        }
        // 4. ptxas on the PTX
        var ptxas = Directory.Exists(Path.Combine(here, ".toolchain", "nvcc"))
            ? Directory.GetFiles(Path.Combine(here, ".toolchain", "nvcc"), "ptxas", SearchOption.AllDirectories).FirstOrDefault() : null;
        if (ptxas != null)
            foreach (var k in new[] { "MainKernel", "ReduceKernel" })
            {
                var (rc, txt) = Run(ptxas, "-arch=sm_86", "-v", Path.Combine(outDir, "ptx", k + ".ptx"), "-o", Path.Combine(outDir, "ptx", k + ".cubin"));
                var mm = Regex.Match(txt, @"Function properties for Kernel_\w+\n\s*(\d+) bytes stack frame, (\d+) bytes spill stores, (\d+) bytes spill loads");
                var rg = Regex.Match(txt, @"Compiling entry function 'Kernel_\w+'[\s\S]*?Used (\d+) registers");
                string det = rc == 0 ? $"{(rg.Success ? rg.Groups[1].Value : "?")} registers, " + (mm.Success ? $"stack {mm.Groups[1].Value} B, spill stores {mm.Groups[2].Value} B, spill loads {mm.Groups[3].Value} B" : "")
                                     : (txt.Length > 400 ? txt[^400..] : txt);
                Add($"{k}.ptx assembled for sm_86 by ptxas ({Path.GetFileName(Path.GetDirectoryName(Path.GetDirectoryName(ptxas)))})", rc == 0, det);
            }
        else Add("PTX assembled for sm_86 by ptxas", null, "not checked: ptxas not installed (setup.sh fetches the nvidia-cuda-nvcc wheel)");
        // a precision-test failure is a result, not an error (BACKEND-TASK section 4): reported, not counted in "ok"
        var core = checks.Where(c => !c!["what"]!.GetValue<string>().StartsWith("precision test")).ToList();
        bool all = core.All(c => c!["ok"] is not JsonValue v || !v.TryGetValue<bool>(out var b) || b);
        var o = new JsonObject
        {
            ["platform"] = "dotnet", ["command"] = "gpu-check-cpu", ["model"] = m, ["ok"] = all,
            ["precision_test"] = ptest, ["error"] = all ? null : string.Join("; ", core.Where(c => c!["ok"] is JsonValue v && v.TryGetValue<bool>(out var b) && !b).Select(c => c!["what"]!.GetValue<string>())),
            ["precision"] = prec, ["route"] = acc["route"]?.GetValue<string>(), ["checks"] = checks.DeepClone(),
            ["note"] = "No GPU execution was done in the cloud", ["toolchain"] = acc["toolchain"]?.GetValue<string>(),
        };
        o["ptx_switches"] = acc["ptx_switches"]?.DeepClone(); o["ptx_f64"] = acc["ptx_f64"]?.DeepClone();     // PtxCount.cs
        Console.WriteLine(o.ToJsonString());
        return 0;
    }
}
