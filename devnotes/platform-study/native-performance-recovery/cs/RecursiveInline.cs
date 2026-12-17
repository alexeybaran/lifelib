using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace NativeStudy;

// A fill can publish on success without marking an active key iff no execution
// of its formula can call back into it. Work on the original bound tree, before
// renaming Cells or specializing powers. Unknown effects invalidate all callers.
internal static class RecursiveInline
{
    internal static HashSet<MethodDeclarationSyntax> Prove(SemanticModel model,
        IEnumerable<MethodDeclarationSyntax> methods, bool wide, bool turbo)
    {
        var cells = new Dictionary<IMethodSymbol,MethodDeclarationSyntax>(SymbolEqualityComparer.Default);
        foreach (var m in methods) cells.Add(model.GetDeclaredSymbol(m)!, m);
        var edges = cells.Values.ToDictionary(m => m, _ => new HashSet<MethodDeclarationSyntax>());
        var opaque = new HashSet<MethodDeclarationSyntax>();
        var core = model.Compilation.GetSpecialType(SpecialType.System_Object).ContainingAssembly;
        var math = core.GetTypeByMetadataName("System.Math");
        var table = model.Compilation.GetTypeByMetadataName(typeof(Table<>).FullName!);
        if (table?.ContainingAssembly.Identity.Name != typeof(Table<>).Assembly.GetName().Name)
            table = null;

        // Bind runtime primitives by their declaring assembly and type, never by
        // spelling alone. A model helper shadowing PeriodIndex stays opaque.
        var runtime = wide ? model.Compilation.GetTypeByMetadataName(typeof(PolicyProjection).FullName!) : null;
        if (runtime?.ContainingAssembly.Identity.Name != typeof(PolicyProjection).Assembly.GetName().Name)
            runtime = null;

        bool IsTable(ISymbol member) => table is not null &&
            SymbolEqualityComparer.Default.Equals(member.ContainingType.OriginalDefinition, table);

        bool Known(IOperation op, MethodDeclarationSyntax caller)
        {
            switch (op)
            {
                case IInvocationOperation call:
                    var target = call.TargetMethod;
                    if (call.IsVirtual || target.IsVirtual || target.IsOverride || target.IsAbstract ||
                        target.MethodKind != MethodKind.Ordinary || target.IsGenericMethod) return false;
                    if (target.IsStatic && runtime != null &&
                        SymbolEqualityComparer.Default.Equals(target.ContainingType, runtime))
                        return target.Name is nameof(PolicyProjection.PeriodIndex)
                            or nameof(PolicyProjection.MonthInPeriod) or nameof(PolicyProjection.MonthlyEffectiveRate);
                    if (target.IsStatic)
                        return SymbolEqualityComparer.Default.Equals(target.ContainingType, math)
                            && target.Parameters.All(p => Primitive(p.Type));
                    if (IsTable(target)) return target.Name is "Size" or "Stride";
                    if (call.Instance is not IInstanceReferenceOperation
                            { ReferenceKind: InstanceReferenceKind.ContainingTypeInstance } ||
                        !cells.TryGetValue(target, out var callee)) return false;
                    edges[caller].Add(callee);
                    return true;
                case IPropertyReferenceOperation read:
                    var property = read.Property;
                    if (property.IsVirtual || property.IsOverride || property.IsStatic ||
                        !property.ContainingType.IsSealed || property.SetMethod != null) return false;
                    if (IsTable(property)) return property.IsIndexer;
                    return property.DeclaringSyntaxReferences.Length == 1 &&
                        property.DeclaringSyntaxReferences[0].GetSyntax() is PropertyDeclarationSyntax
                        { ExpressionBody: null, AccessorList.Accessors: [{ Body: null, ExpressionBody: null }] }
                        && property.GetMethod is { IsExtern: false };
                case IFieldReferenceOperation field:
                    return (!field.Field.IsStatic || field.Field.IsConst) && Primitive(field.Type);
                case IObjectCreationOperation creation:
                    return creation.Constructor is { Parameters: [{ Type.SpecialType: SpecialType.System_String }] }
                        && creation.Initializer == null &&
                        SymbolEqualityComparer.Default.Equals(creation.Type?.ContainingAssembly, core)
                        && (creation.Type?.ToDisplayString() is "System.ArgumentException" or "System.DivideByZeroException"
                            || wide && creation.Type?.ToDisplayString() == "System.Collections.Generic.KeyNotFoundException"
                            || turbo && creation.Type?.ToDisplayString() is "System.InvalidOperationException" or "System.OverflowException");
                case IInterpolatedStringOperation text:
                    return text.Type?.SpecialType == SpecialType.System_String;
                case IInterpolationOperation { Expression: IConversionOperation boxing } when wide:
                    return Primitive(boxing.Type) || (boxing.Type?.SpecialType == SpecialType.System_Object
                        && boxing.OperatorMethod == null && Primitive(boxing.Operand.Type));
                case IInterpolationOperation item:
                    return Primitive(item.Expression.Type);
                case IArgumentOperation arg:
                    return arg.Parameter?.RefKind == RefKind.None &&
                        !arg.InConversion.IsUserDefined && !arg.OutConversion.IsUserDefined;
                case IConversionOperation { Parent: IInterpolationOperation, Type.SpecialType: SpecialType.System_Object } box when wide:
                    return box.OperatorMethod == null && Primitive(box.Operand.Type);
                // Roslyn inserts a reference conversion between throw and new.
                // The constructor and every message argument still pass the
                // ordinary closed-world check above. No user conversions qualify.
                case IConversionOperation { Parent: IThrowOperation, Operand: IObjectCreationOperation,
                        IsImplicit: true, OperatorMethod: null } thrown when turbo:
                    return thrown.Conversion.IsReference && SymbolEqualityComparer.Default.Equals(
                        thrown.Type, core.GetTypeByMetadataName("System.Exception"));
                case IConversionOperation cast:
                    return cast.OperatorMethod == null && Primitive(cast.Type) && Primitive(cast.Operand.Type);
                case IBinaryOperation binary:
                    return binary.OperatorMethod == null && Primitive(binary.LeftOperand.Type)
                        && Primitive(binary.RightOperand.Type);
                case IUnaryOperation unary:
                    return unary.OperatorMethod == null && Primitive(unary.Operand.Type);
                case IForLoopOperation loop when wide:
                    return loop.Condition?.Type?.SpecialType == SpecialType.System_Boolean;
                case ICompoundAssignmentOperation update when wide:
                    return update.Target is ILocalReferenceOperation && update.OperatorMethod == null &&
                        !update.InConversion.IsUserDefined && !update.OutConversion.IsUserDefined &&
                        Primitive(update.Target.Type) && Primitive(update.Value.Type);
                case IIncrementOrDecrementOperation increment when wide:
                    return increment.Target is ILocalReferenceOperation && increment.OperatorMethod == null
                        && Primitive(increment.Target.Type);
                // Saturating an age or year parameter mutates only the native
                // stack copy. Ref arguments, captured variables and fields stay opaque.
                case ISimpleAssignmentOperation { Target: IParameterReferenceOperation
                        { Parameter.RefKind: RefKind.None } } local when turbo:
                    return !local.IsRef && Primitive(local.Type);
                case ISimpleAssignmentOperation assign:
                    return assign.Target is ILocalReferenceOperation && Primitive(assign.Type);
                case IConditionalOperation condition:
                    return condition.Condition.Type?.SpecialType == SpecialType.System_Boolean;
                case IMethodBodyOperation or IBlockOperation or IReturnOperation or IThrowOperation
                    or IVariableDeclarationGroupOperation or IVariableDeclarationOperation
                    or IVariableDeclaratorOperation or IVariableInitializerOperation
                    or IInstanceReferenceOperation or ILocalReferenceOperation or IParameterReferenceOperation
                    or IExpressionStatementOperation or IParenthesizedOperation or ILiteralOperation
                    or IInterpolatedStringTextOperation or IDefaultValueOperation:
                    return true;
                default:
                    return false;
            }
        }

        foreach (var (symbol, m) in cells)
            if (symbol.IsStatic || symbol.IsVirtual || symbol.IsOverride || !symbol.ContainingType.IsSealed ||
                !Primitive(symbol.ReturnType) || symbol.Parameters.Any(p => !Primitive(p.Type)) ||
                model.GetOperation(m) is not IMethodBodyOperation body ||
                !body.DescendantsAndSelf().All(op => Known(op, m)))
                opaque.Add(m);

        // A downstream cycle is still guarded at each member of that cycle.
        // Only a path back to this particular fill would require its own guard.
        var safe = new HashSet<MethodDeclarationSyntax>();
        foreach (var root in cells.Values)
        {
            var pending = new Stack<MethodDeclarationSyntax>();
            var seen = new HashSet<MethodDeclarationSyntax>();
            pending.Push(root);
            bool proven = true;
            while (proven && pending.TryPop(out var m))
            {
                if (!seen.Add(m)) continue;
                if (opaque.Contains(m) || edges[m].Contains(root)) { proven = false; break; }
                foreach (var child in edges[m]) pending.Push(child);
            }
            if (proven) safe.Add(root);
        }
        return safe;
    }

    private static bool Primitive(ITypeSymbol? type) => type?.SpecialType is
        SpecialType.System_Boolean or SpecialType.System_Int32 or SpecialType.System_Int64 or SpecialType.System_Double;
}
