# Convert the restricted, native Julia cell expressions to the existing scheduler's syntax.
using JSON

const BUILTINS = Dict(:pyint => "int", :Float64 => "float", :truthy => "bool",
    :pyround => "round", :pymin => "min", :pymax => "max", :pyfloor => "math.floor")
const INFIX = Dict(:+ => "+", :- => "-", :* => "*", :/ => "/", :pypow => "**",
    :fld => "//", :mod => "%", :(==) => "==", :(!=) => "!=", :(<) => "<",
    :(>) => ">", :(<=) => "<=", :(>=) => ">=")
const RANGES = Set([:colon, Symbol(":")])
const RENAMED = Dict(:end_=>:end, :local_=>:local, :global_=>:global)

value(x::Bool) = x ? "True" : "False"
value(x::Number) = repr(x)
value(x::String) = JSON.json(x)
value(x::QuoteNode) = value(x.value)
value(x::Symbol) = string(get(RENAMED, x, x) === :nothing ? :None : get(RENAMED, x, x))

block(x) = x isa Expr && x.head === :block ? filter(n -> !(n isa LineNumberNode), x.args) : [x]
arguments(x) = join(value.(x), ", ")

function offset(n)
    n isa Integer && return string(n - 1)
    if n isa Expr && n.head === :call && n.args[1] === :+ && n.args[end] === 1
        args = n.args[2:end-1]
        return length(args) == 1 ? value(only(args)) : "(" * join(value.(args), " + ") * ")"
    end
    return "(" * value(n) * " - 1)"
end

function value(x::Expr)
    a = x.args
    if x.head === :call
        op, args = first(a), a[2:end]
        if op === :!
            return "(not $(value(only(args))))"
        elseif op === :truthy
            return value(only(args))
        elseif op in RANGES
            lo, hi = args
            stop = hi isa Expr && hi.head === :call && hi.args[1] === :- && hi.args[end] === 1 ?
                value(hi.args[2]) : "($(value(hi)) + 1)"
            return "range($(value(lo)), $stop)"
        elseif haskey(INFIX, op)
            if length(args) == 1
                return "($(INFIX[op])$(value(only(args))))"
            end
            return "(" * join(value.(args), " $(INFIX[op]) ") * ")"
        elseif op === :isa
            return "isinstance($(value(args[1])), $(args[2] === :Bool ? "bool" : "int"))"
        end
        name = op isa Symbol ? get(BUILTINS, op, string(op)) : value(op)
        return "$name($(arguments(args)))"
    elseif x.head in (:&&, :||)
        op = x.head === :&& ? " and " : " or "
        return "(" * join(value.(a), op) * ")"
    elseif x.head === :comparison
        return "(" * join([iseven(i) ? INFIX[v] : value(v) for (i, v) in enumerate(a)], " ") * ")"
    elseif x.head === :if
        yes, no = only(block(a[2])), only(block(a[3]))
        return "($(value(yes)) if $(value(a[1])) else $(value(no)))"
    elseif x.head === :.
        return "$(value(a[1])).$(value(a[2]))"
    elseif x.head === :ref
        base = value(a[1])
        startswith(base, "data.") && (base *= "()")
        return "$base[" * join(offset.(a[2:end]), ", ") * "]"
    elseif x.head === :tuple
        return "(" * arguments(a) * (length(a) == 1 ? ",)" : ")")
    elseif x.head === :block
        return value(only(block(x)))
    elseif x.head === :curly
        return value(first(a))
    end
    error("Unsupported Julia expression $(repr(x))")
end

function statements(x, indent)
    io = IOBuffer()
    for stmt in block(x)
        if stmt === :nothing
            println(io, indent, "pass")
            continue
        end
        stmt isa Expr || error("Unsupported Julia statement $(repr(stmt))")
        a = stmt.args
        if stmt.head === :return
            println(io, indent, "return ", value(only(a)))
        elseif stmt.head in (:(=), :(+=), :(-=), :(*=), :(/=))
            println(io, indent, value(a[1]), " ", stmt.head, " ", value(a[2]))
        elseif stmt.head in (:if, :elseif)
            println(io, indent, "if ", value(a[1]), ":")
            print(io, statements(a[2], indent * "    "))
            if length(a) == 3
                println(io, indent, "else:")
                print(io, statements(a[3], indent * "    "))
            end
        elseif stmt.head === :for
            assignment = a[1].args
            println(io, indent, "for ", value(assignment[1]), " in ", value(assignment[2]), ":")
            print(io, statements(a[2], indent * "    "))
        elseif stmt.head === :call && a[1] === :throw
            println(io, indent, "raise ValueError()")
        elseif stmt.head === :continue || stmt.head === :break
            println(io, indent, stmt.head)
        else
            error("Unsupported Julia statement $(repr(stmt))")
        end
    end
    return String(take!(io))
end

function collect_cells!(cells, x)
    x isa Expr || return
    if x.head === :macrocall && first(x.args) === Symbol("@cell")
        fn = last(x.args)
        signature, body = fn.args
        ret = ""
        if signature.head === :(::)
            signature, rt = signature.args
            ret = " -> " * string(rt)
        end
        name, args... = signature.args
        parameters = [a isa Expr && a.head === :(::) ? value(a.args[1]) : value(a) for a in args]
        cells[string(name)] = "def $name(" * join(parameters, ", ") * ")$ret:\n" * statements(body, "    ")
        return
    end
    foreach(a -> collect_cells!(cells, a), x.args)
end

function cell_expressions(source)
    cells = Dict{String,String}()
    collect_cells!(cells, Meta.parseall(source))
    return cells
end

if abspath(PROGRAM_FILE) == @__FILE__
    println(JSON.json(cell_expressions(read(stdin, String))))
end
