# Compare native syntax with line information removed, so a comment-only
# edit or a moved method does not force a new model instance.
without_lines(x) = x
without_lines(x::Expr) = Expr(x.head, map(without_lines, filter(a -> !(a isa LineNumberNode), x.args))...)

# Keep the native argument expressions and branch predicates as part of the
# schedule signature. The displayed dependency classes group different keys
# and dynamic offsets together and therefore cannot key a compiled program.
function schedule_syntax(cell, names)
    expressions = Expr[]
    function visit(node)
        node isa Expr || return
        if node.head === :call && node.args[1] in names
            push!(expressions, without_lines(node))
        elseif node.head in (:if, :elseif, :&&, :||)
            condition = node.args[1]
            push!(expressions, Expr(node.head, without_lines(condition)))
        elseif node.head in (:(=), :(+=), :(-=), :(*=), :(/=))
            # A local variable can supply a computed month or another key.
            push!(expressions, without_lines(node))
        end
        foreach(visit, node.args)
    end
    visit(cell.body)
    return expressions
end

function revision(source)
    code = Meta.parse(source)
    code isa Expr && code.head === :module || error("Expected one native product module")
    body = code.args[end]
    declarations = findall(body.args) do statement
        statement isa Expr && statement.head === :macrocall && statement.args[1] === Symbol("@cells")
    end
    i = only(declarations)
    cells = NativeCells.definitions(body.args[i].args[end])
    layout = (without_lines(Expr(:block, deleteat!(copy(body.args), i)...)),
              [(c.name, c.args, c.result) for c in cells])
    return layout, cells
end

function revise_model(model, old_text, new_text, path)
    old_layout, old_cells = revision(old_text)
    layout, cells = revision(new_text)
    if layout != old_layout
        return load_model(new_text, path), length(cells), true, true
    end
    changed = [new for (old, new) in zip(old_cells, cells) if without_lines(old.body) != without_lines(new.body)]
    names = Set(c.name for c in cells)
    refs = Set(fieldnames(model.Refs))
    edges = [edge for c in cells for edge in NativeCells.dependencies(c, names)]
    dependency_changed = edges != model.NATIVE_DEPENDENCIES[] || any(c -> c.result in (:Int, :Bool), changed) ||
        any(schedule_syntax(old, names) != schedule_syntax(new, names) for (old, new) in zip(old_cells, cells))
    # Lower the entire edit before installing methods in the live module.
    methods = [method(cell, names, refs) for cell in changed
               for method in (NativeCells.body_method, NativeCells.loop_body_method)]
    for method in methods
        Meta.lower(model, method).head === :error && error("Invalid edited Julia method")
    end
    foreach(method -> Core.eval(model, method), methods)
    model.NATIVE_DEPENDENCIES[] = edges
    empty!(model.LOOP_HISTORY)
    append!(model.LOOP_HISTORY, NativeCells.history_statements(cells, names, refs))
    return model, length(changed), dependency_changed, false
end
