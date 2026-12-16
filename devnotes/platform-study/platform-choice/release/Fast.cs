using System.Text;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace NativeStudy;

static class Fast
{
    // One typed toolkit cache per method. Scalar cells use a single value.
    public static void Memo(StringBuilder code, MethodDeclarationSyntax m, StringBuilder reset, bool current)
    {
        string type = m.ReturnType.ToString(), name = m.Identifier.Text;
        string signature = $"public {type} {name}{m.ParameterList}";
        var parameters = m.ParameterList.Parameters;
        string args = string.Join(", ",parameters.Select(p => p.Identifier.Text));
        if (current && parameters.Count == 1 && args == "month")
        {
            code.AppendLine($$"""
                private long last{{name}} = -1;
                private {{type}} value{{name}};
                [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                {{signature}} {
                    if (month < 0) return Compute{{name}}(month);
                    if (last{{name}} != month) {
                        value{{name}} = Compute{{name}}(month);
                        last{{name}} = month;
                    }
                    return value{{name}};
                }
                """);
            reset.AppendLine($"last{name} = -1;");
            return;
        }
        if (parameters.Count == 0)
        {
            code.AppendLine($$"""
                private bool has{{name}};
                private {{type}} value{{name}};
                [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
                {{signature}} {
                    if (!has{{name}}) { value{{name}} = Compute{{name}}(); has{{name}} = true; }
                    return value{{name}};
                }
                """);
            reset.AppendLine($"has{name} = false;");
            return;
        }
        if (parameters.Any(p => p.Type!.ToString() != "long"))
        {
            code.AppendLine($"{signature} => Compute{name}({args});");
            return;
        }
        string cache = (parameters.Count,type) switch {
            (1,"double") => "MemoF", (1,"long" or "bool") => "MemoL",
            (2,"double") => "MemoF2", _ => throw new NotSupportedException(signature)
        };
        string convert = type == "bool" ? " ? 1L : 0L" : "";
        string result = type == "bool" ? "r != 0" : "r";
        code.AppendLine($$"""
            private Pilot.Runtime.{{cache}} memo{{name}} = new();
            [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
            {{signature}} {
                if (!memo{{name}}.TryGet({{args}}, out var r)) {
                    r = Compute{{name}}({{args}}){{convert}};
                    memo{{name}}.Set({{args}},r);
                }
                return {{result}};
            }
            """);
        reset.AppendLine($"memo{name}.Reset();");
    }
}

// Give each floating power site its own last-argument cache, owned by this worker.
public struct Power
{
    double x = double.NaN, y, result;
    int flags;
    public Power() { }
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.AggressiveInlining)]
    public double Eval(double a, double b)
    {
        if (!(a > 0) || !double.IsFinite(b)) return Math.Pow(a,b);
        int error = 0;
        double value = Backend.R.PowM(a,b,ref x,ref y,ref result,ref flags,ref error);
        return error == 0 ? value : Math.Pow(a,b);
    }
}

sealed class Powers : Microsoft.CodeAnalysis.CSharp.CSharpSyntaxRewriter
{
    public readonly StringBuilder Fields = new();
    int next;
    public override Microsoft.CodeAnalysis.SyntaxNode? VisitInvocationExpression(InvocationExpressionSyntax node)
    {
        var call = (InvocationExpressionSyntax)base.VisitInvocationExpression(node)!;
        if (call.Expression.ToString() != "Math.Pow") return call;
        string site = $"power{next++}";
        Fields.AppendLine($"private Power {site} = new();");
        return call.WithExpression(Microsoft.CodeAnalysis.CSharp.SyntaxFactory.ParseExpression(site + ".Eval"));
    }
}
