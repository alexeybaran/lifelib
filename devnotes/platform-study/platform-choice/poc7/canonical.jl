# Julia preserves macro call locations through remove_linenums!. The directory
# of the disposable stage varies per invocation. Canonicalize only its two
# generator filenames, keeping the line numbers and all executable content.
function portable_report(node)
    if node isa LineNumberNode
        for file in ("loop.jl", "main.jl")
            node.file == Symbol(joinpath(@__DIR__, file)) && return LineNumberNode(node.line, Symbol(file))
        end
    elseif node isa Expr
        for i in eachindex(node.args)
            node.args[i] = portable_report(node.args[i])
        end
    end
    return node
end
