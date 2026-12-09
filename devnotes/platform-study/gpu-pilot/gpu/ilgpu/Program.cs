// The ILGPU driver (hand-written, model independent): builds the Book on the accelerator, runs the book in chunks,
// reports times (compile, upload, kernel, copy back), device memory and the errors as one JSON line.
//   dotnet PilotGpu.dll --inputs DIR --book shipped|timing|N [--device cuda|cpu] [--modular 1] [--chunk C]
//                    [--reps 3] [--perpol FILE] [--totals FILE]
using System.Diagnostics;
using System.Reflection;
using System.Text.Json;
using ILGPU;
using ILGPU.Algorithms;
using ILGPU.Runtime;
using ILGPU.Runtime.CPU;
using ILGPU.Runtime.Cuda;
using Pilot.Generated;
using Pilot.Gpu;
using Pilot.Runtime;

static class Program
{
    static int Main(string[] args)
    {
        var a = new Dictionary<string, string>();
        for (int i = 0; i + 1 < args.Length; i += 2) a[args[i].TrimStart('-')] = args[i + 1];
        string inputs = a["inputs"], bookKind = a.GetValueOrDefault("book", "timing"), devKind = a.GetValueOrDefault("device", "cuda");
        bool modular = a.GetValueOrDefault("modular", "0") == "1";
        int reps = int.Parse(a.GetValueOrDefault("reps", "3"));
        if (a.ContainsKey("ptx")) return EmitPtx(a["ptx"], a.GetValueOrDefault("sm", "86"));
        var res = JsonDocument.Parse(File.ReadAllText(Path.Combine(inputs, "results.json"))).RootElement;
        int P = res.GetProperty("points").GetInt32(), T = res.GetProperty("T").GetInt32();
        long N = bookKind == "shipped" ? P : bookKind == "timing" ? res.GetProperty("timing_policies").GetInt64() : long.Parse(bookKind);
        var o = new Dictionary<string, object> { ["model"] = GenG.Model, ["route"] = "ilgpu", ["policies"] = N,
            ["precision"] = typeof(real) == typeof(double) ? "float64" : "float32", ["modular"] = modular };
        var sw = Stopwatch.StartNew();
        // cpu: ILGPU's CPU accelerator shaped like the GPU (warps of 32, 4 warps per group), to check the logic
        using var ctx = devKind == "cpu"
            ? Context.Create(b => b.CPU(new CPUDevice(32, Kernels.WARPS, Math.Max(1, Environment.ProcessorCount))).Math(MathMode.Default).EnableAlgorithms())
            : Context.Create(b => b.Cuda().Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms());
        Accelerator acc = devKind == "cpu" ? ctx.GetCPUDevice(0).CreateAccelerator(ctx)
                                           : ctx.GetCudaDevice(0).CreateAccelerator(ctx);
        o["device"] = acc.Name; o["accelerator_type"] = acc.AcceleratorType.ToString();
        o["device_memory_mb"] = acc.MemorySize / 1048576.0;
        // the Book: data arrays on the device, the struct's fields set by name
        var data = new Data(inputs);
        long rowsN = modular ? P : N;
        var rows = new long[rowsN];
        for (long n = 0; n < rowsN; n++) rows[n] = n % P;
        var bufs = new List<MemoryBuffer>();
        object book = new GenG.Book();
        var bt = typeof(GenG.Book);
        long dataBytes = 0;
        var tu = Stopwatch.StartNew();
        foreach (var (name, role, dn, pt) in GenG.Fields)
        {
            var f = bt.GetField(name);
            if (role == "scalar")
            {
                if (f.FieldType == typeof(long)) f.SetValue(book, data.ScalarI(dn));
                else f.SetValue(book, (real)data.ScalarF(dn));
            }
            else if (role == "policy" || role == "table")
            {
                bool isF = f.FieldType == typeof(ArrayView<real>);
                if (isF)
                {
                    var src = role == "policy" ? data.PolicyF(dn, rows) : data.TableF(dn, rows, pt);
                    var arr = src.Select(x => (real)x).ToArray();
                    var mb = acc.Allocate1D(arr); bufs.Add(mb); dataBytes += mb.LengthInBytes;
                    f.SetValue(book, mb.View.AsContiguous());
                }
                else
                {
                    var arr = role == "policy" ? data.PolicyI(dn, rows) : data.TableI(dn, rows, pt);
                    var mb = acc.Allocate1D(arr); bufs.Add(mb); dataBytes += mb.LengthInBytes;
                    f.SetValue(book, mb.View.AsContiguous());
                }
            }
            else f.SetValue(book, data.Dim(dn, int.Parse(role.Substring(3)), rows, pt));
        }
        acc.Synchronize();
        o["upload_s"] = tu.Elapsed.TotalSeconds; o["data_bytes"] = dataBytes;
        var B = (GenG.Book)book;
        var tc = Stopwatch.StartNew();
        var kmain = acc.LoadStreamKernel<GenG.Book, long, int, int, int, ArrayView<double>, ArrayView<double>, int, ArrayView<long>>(Kernels.MainKernel);
        var kred = acc.LoadAutoGroupedStreamKernel<Index1D, ArrayView<double>, int, int, ArrayView<double>>(Kernels.ReduceKernel);
        o["kernel_load_s"] = tc.Elapsed.TotalSeconds;
        int K = Kernels.BLOCK;
        long chunk = long.Parse(a.GetValueOrDefault("chunk", "65536"));
        chunk = Math.Max(K, Math.Min(chunk, N) / K * K);
        long nbMax = (Math.Min(chunk, N) + K - 1) / K;
        using var part = acc.Allocate1D<double>(nbMax * GenG.NQ * T);
        using var tot = acc.Allocate1D<double>(GenG.NQ * T);
        using var err = acc.Allocate1D<long>(4);
        bool perpol = a.ContainsKey("perpol");
        using var pp = acc.Allocate1D<double>(perpol ? N * GenG.NQ * T : 1);
        o["device_bytes_allocated"] = dataBytes + part.LengthInBytes + tot.LengthInBytes + pp.LengthInBytes;
        double[] totals = null; long[] e = null; double[] ppHost = null;
        double RunOnce()
        {
            tot.MemSetToZero(); pp.MemSetToZero();
            err.CopyFromCPU(new long[] { 0, 0, long.MaxValue, 0 });
            acc.Synchronize();
            var t0 = Stopwatch.StartNew();
            for (long n0 = 0; n0 < N; n0 += chunk)
            {
                long cnt = Math.Min(chunk, N - n0);
                int nb = (int)((cnt + K - 1) / K);
                kmain(new KernelConfig(nb, K), B, n0, (int)cnt, modular ? P : 0, T, part.View,
                      perpol ? pp.View.SubView(n0 * GenG.NQ * T, cnt * GenG.NQ * T) : pp.View, perpol ? 1 : 0, err.View);
                kred(GenG.NQ * T, part.View, nb, T, tot.View);
                acc.Synchronize();
            }
            return t0.Elapsed.TotalSeconds;
        }
        double first = RunOnce();
        var warm = new List<double>();
        for (int r = 0; r < reps; r++) warm.Add(RunOnce());
        var td = Stopwatch.StartNew();
        totals = tot.GetAsArray1D(); e = err.GetAsArray1D();
        if (perpol) ppHost = pp.GetAsArray1D();
        o["d2h_s"] = td.Elapsed.TotalSeconds;
        if (e[2] == long.MaxValue) e[2] = -1;
        o["first_run_s"] = first; o["warm_runs_s"] = warm; o["best_s"] = warm.Count > 0 ? warm.Min() : first;
        o["errors"] = e; o["chunk"] = chunk;
        if (a.TryGetValue("totals", out var tfile))
        {
            using var w = new BinaryWriter(File.Create(tfile));
            foreach (var x in totals) w.Write(x);
        }
        if (perpol) { using var w = new BinaryWriter(File.Create(a["perpol"])); foreach (var x in ppHost) w.Write(x); }
        foreach (var b in bufs) b.Dispose();
        acc.Dispose();
        o["process_s"] = sw.Elapsed.TotalSeconds;
        Console.WriteLine("RESULT: " + JsonSerializer.Serialize(o));
        return 0;
    }

    // --ptx DIR: compile both kernels to PTX with ILGPU's CUDA back end, with no GPU and no CUDA driver needed;
    // checks that ILGPU can translate the generated model (the GPU run then only assembles and loads the PTX).
    static int EmitPtx(string dir, string sm)
    {
        Directory.CreateDirectory(dir);
        var arch = (CudaArchitecture)typeof(CudaArchitecture).GetField("SM_" + sm)!.GetValue(null)!;
        using var ctx = Context.Create(b => b.Math(MathMode.Default).Optimize(OptimizationLevel.O2).EnableAlgorithms());
        using var be = new ILGPU.Backends.PTX.PTXBackend(ctx, arch, CudaInstructionSet.ISA_88, null!);
        var o = new Dictionary<string, object> { ["model"] = GenG.Model,
            ["precision"] = typeof(real) == typeof(double) ? "float64" : "float32", ["arch"] = "sm_" + sm };
        foreach (var (name, explicitGroups) in new[] { ("MainKernel", true), ("ReduceKernel", false) })
        {
            var mi = typeof(Kernels).GetMethod(name)!;
            var ep = explicitGroups ? ILGPU.Backends.EntryPoints.EntryPointDescription.FromExplicitlyGroupedKernel(mi)
                                    : ILGPU.Backends.EntryPoints.EntryPointDescription.FromImplicitlyGroupedKernel(mi);
            var sw = Stopwatch.StartNew();
            var spec = KernelSpecialization.Empty;
            var ck = (ILGPU.Backends.PTX.PTXCompiledKernel)be.Compile(ep, spec);
            File.WriteAllText(Path.Combine(dir, name + ".ptx"), ck.PTXAssembly);
            o[name + "_compile_s"] = sw.Elapsed.TotalSeconds;
            o[name + "_ptx_lines"] = ck.PTXAssembly.Split('\n').Length;
        }
        Console.WriteLine("RESULT: " + JsonSerializer.Serialize(o));
        return 0;
    }
}
