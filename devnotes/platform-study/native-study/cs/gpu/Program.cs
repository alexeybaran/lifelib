using System.Diagnostics;
using System.Text.Json;
using ILGPU;
using ILGPU.Algorithms;
using ILGPU.Backends.EntryPoints;
using ILGPU.Backends.PTX;
using ILGPU.Runtime;
using ILGPU.Runtime.CPU;
using ILGPU.Runtime.Cuda;
using NativeStudy;
using NativeStudy.Device;

try
{
    using var json = JsonDocument.Parse(Console.ReadLine()!);
    var request = json.RootElement;
    var action = args.Single();
    string Get(string name) => request.GetProperty(name).GetString()!;
    string source = File.ReadAllText(Get("source"));
    string precision = Get("precision");
    var sw = Stopwatch.StartNew();
    bool scheduled = Get("mode") == "static";
    InputBook? book = scheduled ? InputBook.Load(Get("inputs"), Get("supplement")) : null;
    TemporalSchedule? schedule = null;
    if (scheduled)
    {
        var compiled = ModelCompiler.Compile(source);
        using var probes = new ModelAssembly(compiled.Image);
        var monthly = ModelCompiler.MonthlyCellIds(source);
        schedule = TemporalSchedule.Discover(probes.Create(book!), book!, monthly);
        Console.WriteLine(JsonSerializer.Serialize(new { step = "static_schedule", seconds = sw.Elapsed.TotalSeconds,
            instances = schedule.Order.Length, flush = schedule.Flush }));
        sw.Restart();
    }
    var kernelType = DeviceCompiler.Compile(source, File.ReadAllText(Get("deviceKernel")), precision == "f32", schedule, book);
    Console.WriteLine(JsonSerializer.Serialize(new { step = "device_source_compilation", seconds = sw.Elapsed.TotalSeconds }));
    if (action == "gpu-build")
    {
        using var ctx = Context.Create(b => b.Optimize(OptimizationLevel.O2).EnableAlgorithms());
        using var backend = new PTXBackend(ctx, CudaArchitecture.SM_86, CudaInstructionSet.ISA_80, null!);
        sw.Restart();
        foreach (var method in new[] { "Replay", "Reduce" })
        {
            var entry = EntryPointDescription.FromImplicitlyGroupedKernel(kernelType.GetMethod(method)!);
            var ptx = (PTXCompiledKernel)backend.Compile(entry, KernelSpecialization.Empty);
            File.WriteAllText(Get("artifact") + "_" + method + ".ptx", ptx.PTXAssembly);
        }
        Console.WriteLine(JsonSerializer.Serialize(new { step = "ptx", compile_s = sw.Elapsed.TotalSeconds,
            precision, gpu_execution = false }));
        return 0;
    }

    using var context = action == "gpu-check-cpu"
        ? Context.Create(b => b.CPU(new CPUDevice(32, 1, 2)).EnableAlgorithms())
        : Context.Create(b => b.Cuda().EnableAlgorithms());
    using Accelerator accelerator = action == "gpu-check-cpu"
        ? context.GetCPUDevice(0).CreateAccelerator(context) : context.GetCudaDevice(0).CreateAccelerator(context);
    if (scheduled)
    {
        int chunk = request.TryGetProperty("gpuChunk", out var requestedChunk) ? requestedChunk.GetInt32() : 256;
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(chunk);
        kernelType.GetMethod("Run")!.Invoke(null, [accelerator, book!, Get("book"), Get("output"), request.GetProperty("reps").GetInt32(), chunk]);
        return 0;
    }
    book = InputBook.Load(Get("inputs"), Get("supplement"));
    sw.Restart();
    var cpu = ModelCompiler.Compile(source);
    using var assembly = new ModelAssembly(cpu.Image);
    var model = assembly.Create(book);
    var len = new CellKey(model.Resolve("proj_len"));
    var roots = book.Quantities.Select(q => {
        var call = book.Calls[q];
        return new CellKey(model.Resolve(call.Cell), B: (int)call.Arguments.ElementAtOrDefault(0),
            C: (int)call.Arguments.ElementAtOrDefault(1));
    }).ToArray();
    var plans = new Plan[book.Policies];
    for (int row = 0; row < plans.Length; row++)
    {
        model.Reset(row);
        plans[row] = model.Record(len, roots, book.Months);
    }
    var plan = Instructions.Flatten(plans);
    Console.WriteLine(JsonSerializer.Serialize(new { step = "device_plan", seconds = sw.Elapsed.TotalSeconds,
        mode = action, device = accelerator.Name }));
    kernelType.GetMethod("Run")!.Invoke(null, [accelerator, book, plan, Get("book"), Get("output"),
                                              request.GetProperty("reps").GetInt32()]);
    return 0;
}
catch (Exception error)
{
    Console.Error.WriteLine(error);
    return 1;
}
