using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy;

// The tuned single-space generator at cac62ffa, expressed over the bound
// native Cell declarations. The original C# bodies are the Compute methods.
// Every Cell is memoized. There is no current-month eviction or pow rewrite.
internal static class RecursivePilot
{
    private static string Literal(string value) => SymbolDisplay.FormatLiteral(value,true);

    public static void Emit(StringBuilder code,SemanticModel model,Dictionary<string,MethodDeclarationSyntax> cells,
        List<object> layout,(string Cell,long[] Arguments)[] roots,bool instrument)
    {
        var reset = new StringBuilder();
        var ids = new Dictionary<string,int>(StringComparer.Ordinal);
        var dispatch = new StringBuilder();
        // Editable formulas may introduce cycles, unlike a validated pilot
        // model. Protect misses wherever non-reentry cannot be proved.
        var acyclic = RecursiveInline.Prove(model,cells.Values,wide:true,turbo:true);
        foreach (var (label,method) in cells)
        {
            EmitCell(code,reset,layout,label,method,instrument,!acyclic.Contains(method));
            var parameters = method.ParameterList.Parameters;
            if (parameters.Any(p => p.Type?.ToString() != "long") ||
                method.ReturnType.ToString() is not ("double" or "bool" or "long")) continue;
            int id = ids.Count;
            ids.Add(label,id);
            string arguments = string.Join(", ",parameters.Select((_,i) => $"a[{i}]"));
            string call = $"{method.Identifier}({arguments})";
            if (method.ReturnType.ToString() == "bool") call = $"({call} ? 1.0 : 0.0)";
            dispatch.AppendLine($"case {id}: return {call};");
        }
        code.AppendLine("protected override void ResetCaches() {").Append(reset).AppendLine("}");
        code.AppendLine("public int CellId(string cell) { switch (cell) {");
        foreach (var (label,id) in ids) code.AppendLine($"case {Literal(label)}: return {id};");
        code.AppendLine("default: throw new ArgumentException(cell); } }");
        code.AppendLine("public double GetFi(int id,long[] a) { switch (id) {").Append(dispatch);
        code.AppendLine("default: throw new ArgumentException(id.ToString()); } }");
        code.AppendLine("public double GetF(string cell,long[] a) => GetFi(CellId(cell),a);");

        // UnseenTask resolves IDs and constructs argument vectors once per
        // worker. Only argument zero changes in the month-major demand loop.
        var selected = string.Join(", ",roots.Select(r => ids[r.Cell]));
        code.AppendLine($"private readonly int[] pilotIds = [{selected}];");
        code.AppendLine("private readonly long[][] pilotArgs = [");
        foreach (var root in roots)
            code.AppendLine("[0L" + string.Concat(root.Arguments.Select(x => $", {x}L")) + "],");
        code.AppendLine("""
            ];
            public long RunPilot(int months,Span<double> totals)
            {
                long n = ProjLen();
                if (n < 0 || n > months || totals.Length < checked(pilotIds.Length * months))
                    throw new ArgumentOutOfRangeException(nameof(months));
                for (int t = 0; t < n; t++)
                    for (int q = 0; q < pilotIds.Length; q++)
                    {
                        var a = pilotArgs[q];
                        a[0] = t;
                        totals[q * months + t] += GetFi(pilotIds[q],a);
                    }
                return PointId();
            }
            """);
    }

    private static void EmitCell(StringBuilder code,StringBuilder reset,List<object> layout,
        string label,MethodDeclarationSyntax method,bool instrument,bool guard)
    {
        string type = method.ReturnType.ToString();
        string name = method.Identifier.ValueText;
        var parameters = method.ParameterList.Parameters;
        string signature = $"public {type} {method.Identifier}{method.ParameterList}";
        string arguments = string.Join(", ",parameters.Select(p => p.Identifier.Text));
        string hit = instrument ? "CacheHits++;" : "";
        string miss = instrument ? "CacheMisses++;" : "";
        string compute = $"Compute{name}({arguments})";
        string cycle = Literal($"Cycle at {label}");
        if (parameters.Count == 0)
        {
            layout.Add(new { label,type,storage="scalar",slots=1,guard });
            reset.AppendLine($"h_{name} = false; v_{name} = default;");
            code.AppendLine($"private bool h_{name}; private {type} v_{name};");
            if (guard)
            {
                code.AppendLine($$"""
                    private bool active_{{name}};
                    private {{type}} Demand_{{name}}()
                    {
                        if (active_{{name}}) throw new InvalidOperationException({{cycle}});
                        active_{{name}} = true;
                        try { return {{compute}}; }
                        finally { active_{{name}} = false; }
                    }
                    """);
                compute = $"Demand_{name}()";
            }
            code.AppendLine($$"""
                {{signature}}
                {
                    if (h_{{name}}) { {{hit}} return v_{{name}}; }
                    {{miss}}
                    v_{{name}} = {{compute}};
                    h_{{name}} = true;
                    return v_{{name}};
                }
                """);
            return;
        }

        string Pack(IEnumerable<string> parts) => parameters.Count == 1 ? parts.Single() : "(" + string.Join(", ",parts) + ")";
        // Preserve signed zeros and NaN payloads in keys of user-added Cells.
        string keyType = Pack(parameters.Select(p => p.Type!.ToString() == "double" ? "long" : p.Type.ToString()));
        string key = Pack(parameters.Select(p => p.Type!.ToString() == "double"
            ? $"BitConverter.DoubleToInt64Bits({p.Identifier})" : p.Identifier.Text));
        if (guard)
        {
            code.AppendLine($$"""
                private readonly System.Collections.Generic.HashSet<{{keyType}}> active_{{name}} = new();
                private {{type}} Demand_{{name}}{{method.ParameterList}}
                {
                    if (!active_{{name}}.Add({{key}})) throw new InvalidOperationException({{cycle}});
                    try { return {{compute}}; }
                    finally { active_{{name}}.Remove({{key}}); }
                }
                """);
            compute = $"Demand_{name}({arguments})";
        }
        bool integers = parameters.All(p => p.Type!.ToString() == "long");
        string memo = (integers,parameters.Count,type) switch
        {
            (true,1,"double") => "MemoF",
            (true,1,"long" or "bool") => "MemoL",
            (true,2,"double") => "MemoF2",
            (true,1,_) => $"Memo1<{type}>",
            (true,2,_) => $"Memo2<{type}>",
            _ => $"MemoN<{keyType},{type}>"
        };
        bool generic = memo.StartsWith("MemoN<",StringComparison.Ordinal);
        bool sentinel = memo is "MemoF" or "MemoL" or "MemoF2";
        string indices = generic ? key : arguments;
        string modifier = memo is "MemoF" or "MemoL" ? "" : "readonly ";
        string action = sentinel ? "Reset" : "Clear";
        layout.Add(new { label,type,storage="Pilot.Runtime."+memo,slots=0,guard,reset=action });
        code.AppendLine($"private {modifier}Pilot.Runtime.{memo} m_{name} = new();");
        reset.AppendLine($"m_{name}.{action}();");

        // The native API accepts arbitrary Int64 keys and every bit pattern
        // of a numeric result. A lazy overflow memo protects large sparse
        // indices and values identical to the toolkit's empty-slot marker.
        string range = "", reservedHit = "", reservedSet = "";
        if (!generic)
        {
            string spill = $"overflow_{name}";
            code.AppendLine($"private Pilot.Runtime.MemoN<{keyType},{type}>? {spill};");
            reset.AppendLine($"{spill}?.Clear();");
            string outside = string.Join(" || ",parameters.Select((p,i) =>
                $"(ulong){p.Identifier} >= {(i == 0 ? 65536 : 256)}UL"));
            range = $$"""
                if ({{outside}})
                {
                    if (({{spill}} ??= new()).TryGet({{key}},out var __prior)) { {{hit}} return __prior; }
                    {{miss}}
                    var __result = {{compute}};
                    {{spill}}.Set({{key}},__result);
                    return __result;
                }
                """;
            if (sentinel && type != "bool")
            {
                string reserved = type == "double"
                    ? "BitConverter.DoubleToInt64Bits(__memo) == Pilot.Runtime.MemoF.SENT"
                    : "__memo == Pilot.Runtime.MemoL.SENT";
                reservedHit = $"if ({spill} != null && {spill}.TryGet({key},out var __exact)) {{ {hit} return __exact; }}";
                reservedSet = $"if ({reserved}) ({spill} ??= new()).Set({key},__memo); else ";
            }
        }
        string expression = memo == "MemoL" && type == "bool" ? $"{compute} ? 1L : 0L" : compute;
        string result = memo == "MemoL" && type == "bool" ? "__memo != 0" : "__memo";
        // Match the toolkit hit path. Keep cold sparse indices, reserved
        // values and cycle handling out of the inlined lookup. MemoF/L/F2
        // use unsigned array bounds on Int64 offsets, including negatives.
        if (sentinel)
        {
            code.AppendLine($$"""
                [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                {{signature}}
                {
                    if (!m_{{name}}.TryGet({{indices}},out var __memo))
                        return Fill_{{name}}({{arguments}});
                    {{hit}}
                    return {{result}};
                }
                private {{type}} Fill_{{name}}{{method.ParameterList}}
                {
                    {{range}}
                    {{reservedHit}}
                    {{miss}}
                    var __memo = {{expression}};
                    {{reservedSet}}m_{{name}}.Set({{indices}},__memo);
                    return {{result}};
                }
                """);
            return;
        }
        code.AppendLine($$"""
            {{signature}}
            {
                {{range}}
                if (!m_{{name}}.TryGet({{indices}},out var __memo))
                {
                    {{reservedHit}}
                    {{miss}}
                    __memo = {{expression}};
                    {{reservedSet}}m_{{name}}.Set({{indices}},__memo);
                }
                else { {{hit}} }
                return {{result}};
            }
            """);
    }
}
