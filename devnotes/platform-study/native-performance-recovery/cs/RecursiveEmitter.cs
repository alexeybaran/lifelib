using System.Text;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy;

internal static class RecursiveEmitter
{
    private const string Inline = "[System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]";

    internal static bool SupportsToolkit(MethodDeclarationSyntax method)
    {
        var parameters = method.ParameterList.Parameters;
        string type = method.ReturnType.ToString();
        return parameters.Count is >= 1 and <= 3 && parameters.All(p => p.Type?.ToString() == "long") &&
            (type == "double" || parameters.Count == 1 && type is "long" or "bool");
    }

    public static void Append(StringBuilder source, MethodDeclarationSyntax method, string label, int months,
                              List<object> layout, bool instrument, string cache, bool currentOnly = false, bool inlineSafe = false, bool direct = false)
    {
        var parameters = method.ParameterList.Parameters;
        string name = method.Identifier.Text;
        string type = method.ReturnType.ToString();
        string args = string.Join(", ", parameters.Select(p => p.Identifier.Text));
        string signature = $"public {type} {name}{method.ParameterList}";
        string hit = instrument ? "CacheHits++;" : "";
        string miss = instrument ? "CacheMisses++;" : "";
        string memo = $"memo{name}";
        bool handover = cache == "dense" && Environment.GetEnvironmentVariable("CS_HANDOVER") == "1";
        bool toolkit = handover && SupportsToolkit(method);
        bool hot = handover && RecursiveHot.Enabled(cache);
        bool current = toolkit && currentOnly && parameters.Count == 1 && args == "month";
        bool scalar = cache is "dense" or "column" or "mono" && parameters.Count == 0;
        int width = 1;
        string? denseIndex = null;
        string? denseBounds = null;
        if (cache is "dense" or "column" or "mono" && parameters.FirstOrDefault()?.Identifier.ValueText == "month" &&
            parameters.All(p => p.Type?.ToString() == "long") && (parameters.Count == 1 ||
            cache is "dense" or "column" && parameters.Count <= 3 && parameters.Skip(1).All(p => p.Identifier.ValueText is "timing" or "i" or "kind")))
        {
            denseIndex = "month";
            denseBounds = $"(ulong)month >= {months}UL";
            foreach (var parameter in parameters.Skip(1))
            {
                // Exact keys outside this layout use the same typed dictionary.
                // These capacities affect storage and speed, independent of domain validity.
                string keyPart = parameter.Identifier.ValueText;
                denseBounds += $" || (ulong){keyPart} >= 16UL";
                denseIndex = cache == "column"
                    ? $"(({denseIndex}) + {keyPart} * {checked(width * months)})"
                    : $"(({denseIndex}) * 16 + {keyPart})";
                width *= 16;
            }
        }
        bool dense = toolkit || denseIndex is not null;
        if (hot && scalar)
        {
            RecursiveHot.Slot(source, method, label, months, layout, hit, miss, inlineSafe);
            return;
        }
        if (toolkit)
        {
            if (direct)
                AppendDirect(source, method, label, months, layout, hit, miss, inlineSafe);
            else if (hot && current)
                RecursiveHot.Slot(source, method, label, months, layout, hit, miss, inlineSafe);
            else
                AppendToolkit(source, method, label, months, layout, current, hot, hit, miss, inlineSafe);
        }
        else
            layout.Add(new { label, type, storage = scalar ? "scalar" : dense ? "dense-with-exact-overflow" : cache == "legacy" ? "legacy-closure" : "typed-sparse", slots = dense ? months * width : 0 });
        if (scalar)
        {
            source.AppendLine($$"""
                private long stamp{{name}};
                private {{type}} value{{name}};
                {{Inline}}
                {{signature}}
                {
                    if (stamp{{name}} == Epoch) { {{hit}} return value{{name}}; }
                    return Fill{{name}}();
                }
                private {{type}} Fill{{name}}()
                {
                    if (stamp{{name}} == -Epoch) throw new InvalidOperationException("Cycle at {{label}}");
                    stamp{{name}} = -Epoch;
                    {{miss}}
                    try
                    {
                        value{{name}} = Compute{{name}}();
                        stamp{{name}} = Epoch;
                        return value{{name}};
                    }
                    catch { stamp{{name}} = 0; throw; }
                }
                """);
            return;
        }
        if (dense && !toolkit)
        {
            source.AppendLine($$"""
                private readonly long[] stamps{{name}} = new long[{{months * width}}];
                private readonly {{type}}[] values{{name}} = new {{type}}[{{months * width}}];
                {{Inline}}
                {{signature}}
                {
                    if ({{denseBounds}}) return Sparse{{name}}({{args}});
                    long index = {{denseIndex}};
                    if (stamps{{name}}[index] == Epoch) { {{hit}} return values{{name}}[index]; }
                    return Fill{{name}}(index, {{args}});
                }
                private {{type}} Fill{{name}}(long index, {{string.Join(", ", parameters)}})
                {
                    if (stamps{{name}}[index] == -Epoch) throw new InvalidOperationException("Cycle at {{label}}/" + month);
                    stamps{{name}}[index] = -Epoch;
                    {{miss}}
                    try
                    {
                        var value = Compute{{name}}({{args}});
                        values{{name}}[index] = value;
                        stamps{{name}}[index] = Epoch;
                        return value;
                    }
                    catch { stamps{{name}}[index] = 0; throw; }
                }
                """);
        }
        string keyTypes = string.Join(", ", parameters.Select(p => p.Type!.ToString()));
        var (keyType, key) = parameters.Count switch
        {
            0 => ("int", "0"),
            1 => (keyTypes, args),
            _ => ($"({keyTypes})", $"({args})"),
        };
        if (handover && parameters.Any(p => p.Type?.ToString() == "double"))
        {
            // Dictionary<double,...> equates both signs of zero and distinct NaN
            // payloads. Native methods may inspect those bits, so retain them.
            string parts = string.Join(", ", parameters.Select(p => p.Type!.ToString() == "double"
                ? $"BitConverter.DoubleToInt64Bits({p.Identifier.Text})" : p.Identifier.Text));
            string types = string.Join(", ", parameters.Select(p => p.Type!.ToString() == "double"
                ? "long" : p.Type!.ToString()));
            (keyType, key) = parameters.Count == 1 ? (types, parts) : ($"({types})", $"({parts})");
        }
        string sparseSignature = dense ? $"private {type} Sparse{name}{method.ParameterList}" : signature;
        if (cache == "legacy")
        {
            source.AppendLine($"private readonly Memo<{keyType},{type}> {memo} = new(1);");
            source.AppendLine($"{signature} => {memo}.Sparse(Epoch, {key}, () => Compute{name}({args}));");
            return;
        }
        source.AppendLine($$"""
            private readonly SparseMemo<{{keyType}}, {{type}}> {{memo}} = new();
            {{sparseSignature}}
            {
                if ({{memo}}.TryRead(Epoch, {{key}}, out var value)) { {{hit}} return value; }
                {{miss}}
                try
                {
                    value = Compute{{name}}({{args}});
                    {{memo}}.Set({{key}}, value);
                    return value;
                }
                catch { {{memo}}.Cancel({{key}}); throw; }
            }
            """);
    }

    // Specialize the handover MemoF/L/F2 hit and reset paths for fixed horizons.
    // The full typed payload (including the toolkit sentinel) is distinct from
    // its epoch. A fixed array permits a ref across recursive calls, unlike an
    // expanding dictionary. Off-grid keys retain the exact sparse demand path.
    private static void AppendDirect(StringBuilder source, MethodDeclarationSyntax method,
        string label, int months, List<object> layout, string hit, string miss, bool inlineSafe)
    {
        var parameters = method.ParameterList.Parameters;
        string type = method.ReturnType.ToString(), name = method.Identifier.Text;
        string args = string.Join(", ", parameters.Select(p => p.Identifier.Text));
        int width = parameters.Count == 1 ? 1 : parameters.Count == 2 ? 16 : 256;
        int slots = checked(width * months);
        string first = parameters[0].Identifier.Text;
        string bounds = $"(ulong){first} >= {months}UL";
        string index = $"(int){first}";
        if (width > 1)
        {
            string key = parameters[1].Identifier.Text;
            bounds += $" || (ulong){key} >= 16UL";
            index = $"(int){first} * 16 + (int){key}";
            if (width == 256)
            {
                // Follow MemoF2's per-row orientation for a pair of small
                // keys. The guard precedes both truncations and all arithmetic.
                string last = parameters[2].Identifier.Text;
                bounds += $" || (ulong){last} >= 16UL";
                index = $"((int){key} * 16 + (int){last}) * {months} + (int){first}";
            }
        }
        // MemoF2 stores one monthly row per secondary key. With fixed
        // capacity these rows fit in one flat array. The bounds above
        // prove the row offset and sum are within the checked slot count.
        // Keep the logical index for cycle reports independent of layout.
        bool rowsByKey = width == 16 && parameters[0].Identifier.ValueText == "month" &&
            Environment.GetEnvironmentVariable("CS_MEMO_ROWS") == "1";
        string physical = index;
        if (rowsByKey)
        {
            physical = $"(int){parameters[1].Identifier.Text} * {months} + (int){first}";
            layout.Add(new { label, type, storage = "direct-epoch", slots, width, overflow = "typed-sparse",
                indexOrder = "key-month", rowLength = months });
        }
        else layout.Add(new { label, type, storage = "direct-epoch", slots, width, overflow = "typed-sparse" });
        string publish = $$"""
            {{miss}}
            __slot.Value = Compute{{name}}({{args}});
            __slot.Epoch = Epoch;
            return __slot.Value;
            """;
        source.AppendLine($$"""
            private readonly WideMemo<{{type}}>[] direct{{name}} = new WideMemo<{{type}}>[{{slots}}];
            {{Inline}}
            public {{type}} {{name}}{{method.ParameterList}}
            {
                if ({{bounds}}) return Sparse{{name}}({{args}});
                ref var __slot = ref direct{{name}}[{{physical}}];
                if (__slot.Epoch == Epoch) { {{hit}} return __slot.Value; }
            """);
        if (inlineSafe)
        {
            source.AppendLine(publish);
            source.AppendLine("}");
            return;
        }
        string cell = Microsoft.CodeAnalysis.CSharp.SymbolDisplay.FormatLiteral("Cycle at " + label + "/", true);
        source.AppendLine($$"""
                return Fill{{name}}(ref __slot, {{args}});
            }
            private {{type}} Fill{{name}}(ref WideMemo<{{type}}> __slot, {{string.Join(", ", parameters)}})
            {
                if (__slot.Epoch == -Epoch) throw new InvalidOperationException({{cell}} + ({{index}}));
                __slot.Epoch = -Epoch;
                try
                {
                    {{publish}}
                }
                catch { __slot.Epoch = 0; throw; }
            }
            """);
    }

    // Typed demand wrappers follow pilot/dotnet/gen/py2cs.py (cac62ffa,
    // tuned MemoF, MemoL and MemoF2) and the current-key path in release/Fast.cs.
    // The pinned Pilot.Runtime types are staged alongside the driver. Compute*
    // remains the user's Roslyn-bound C# and is invoked only on an actual miss.
    private static void AppendToolkit(StringBuilder source, MethodDeclarationSyntax method,
        string label, int months, List<object> layout, bool current, bool hot, string hit, string miss, bool inlineSafe)
    {
        var parameters = method.ParameterList.Parameters;
        string name = method.Identifier.Text;
        string type = method.ReturnType.ToString();
        string signature = $"public {type} {name}{method.ParameterList}";
        string cell = Microsoft.CodeAnalysis.CSharp.SymbolDisplay.FormatLiteral(label, true);
        if (current)
        {
            layout.Add(new { label, type, storage = "current-with-exact-overflow", slots = 1 });
            source.AppendLine($$"""
                private long stamp{{name}}, last{{name}};
                private {{type}} value{{name}};
                {{Inline}}
                {{signature}}
                {
                    if ((ulong)month >= {{months}}UL) return Sparse{{name}}(month);
                    if (stamp{{name}} == Epoch && last{{name}} == month) { {{hit}} return value{{name}}; }
                    return Fill{{name}}(month);
                }
                private {{type}} Fill{{name}}(long month)
                {
                    if (stamp{{name}} == -Epoch)
                    {
                        if (last{{name}} == month)
                            throw new InvalidOperationException("Cycle at " + {{cell}} + "/" + month);
                        // Preserve the active key across indirect out-of-order demand.
                        return Sparse{{name}}(month);
                    }
                    stamp{{name}} = -Epoch;
                    last{{name}} = month;
                    {{miss}}
                    try
                    {
                        value{{name}} = Compute{{name}}(month);
                        stamp{{name}} = Epoch;
                        return value{{name}};
                    }
                    catch { stamp{{name}} = 0; throw; }
                }
                """);
            return;
        }

        // The small-key row is an injective radix-16 packing only after both
        // bounds checks. No book-specific limit is imposed on the actual Cell.
        var keys = parameters.Select(p => p.Identifier.Text).ToArray();
        string args = string.Join(", ", keys);
        string bounds = $"(ulong){keys[0]} >= {months}UL";
        string row = "0L";
        int width = 1;
        foreach (var key in keys.Skip(1))
        {
            bounds += $" || (ulong){key} >= 16UL";
            row = $"({row} * 16L + {key})";
            width *= 16;
        }
        string memo = width != 1 ? "MemoF2" : type == "double" ? "MemoF" : "MemoL";
        string indices = width == 1 ? keys[0] : $"{keys[0]}, {row}";
        string result = type == "bool" ? "__stored != 0" : "__stored";
        string store = type == "bool" ? "__value ? 1L : 0L" : "__value";
        int slots = checked(months * width);
        layout.Add(new { label, type, storage = "Pilot.Runtime." + memo, slots, width, overflow = "typed-sparse" });
        string save = $"native{name}.Set({indices}, {store});";
        string reserveField = "", reserveLookup = "";
        if (type != "bool")
        {
            string reserved = type == "double"
                ? "BitConverter.DoubleToInt64Bits(__value) == Pilot.Runtime.MemoF.SENT"
                : "__value == Pilot.Runtime.MemoL.SENT";
            if (inlineSafe)
            {
                // A sentinel is a legal result. Keep it in a lazily allocated
                // side table with the same exact dense key as the guarded path.
                reserveField = $"private System.Collections.Generic.Dictionary<int,{type}>? reserved{name};";
                reserveLookup = $$"""
                    int __index = (int)({{keys[0]}} * {{width}}L + {{row}});
                    if (reserved{{name}} is not null && reserved{{name}}.TryGetValue(__index, out var __reserved))
                    { {{hit}} return __reserved; }
                    """;
                save = $"if ({reserved}) (reserved{name} ??= new())[__index] = __value; else {save}";
            }
            else save = $"if ({reserved}) guard{name}.SaveReserved(__index, __value); else {save}";
        }
        if (inlineSafe)
        {
            source.AppendLine($$"""
                private Pilot.Runtime.{{memo}} native{{name}} = new();
                {{reserveField}}
                {{Inline}}
                {{signature}}
                {
                    if ({{bounds}}) return Sparse{{name}}({{args}});
                    if (native{{name}}.TryGet({{indices}}, out var __stored))
                    { {{hit}} return {{result}}; }
                    {{reserveLookup}}
                    {{miss}}
                    var __value = Compute{{name}}({{args}});
                    {{save}}
                    return __value;
                }
                """);
            return;
        }
        string valid = hot ? "" : $"guard{name}.Epoch == Epoch && ";
        string reset = hot ? "" : $$"""
                if (guard{{name}}.Epoch != Epoch)
                {
                    native{{name}}.Reset();
                    guard{{name}}.Reset(Epoch);
                }
            """;
        source.AppendLine($$"""
            private Pilot.Runtime.{{memo}} native{{name}} = new();
            private readonly DemandGuard<{{type}}> guard{{name}} = new({{slots}});
            {{Inline}}
            {{signature}}
            {
                if ({{bounds}}) return Sparse{{name}}({{args}});
                if ({{valid}}native{{name}}.TryGet({{indices}}, out var __stored))
                { {{hit}} return {{result}}; }
                return Fill{{name}}({{args}});
            }
            private {{type}} Fill{{name}}{{method.ParameterList}}
            {
            {{reset}}
                int __index = (int)({{keys[0]}} * {{width}}L + {{row}});
                if (guard{{name}}.TryReservedOrBegin(__index, {{cell}}, out var __value))
                { {{hit}} return __value; }
                try
                {
                    {{miss}}
                    __value = Compute{{name}}({{args}});
                    {{save}}
                    return __value;
                }
                finally { guard{{name}}.End(__index); }
            }
            """);
    }
}
