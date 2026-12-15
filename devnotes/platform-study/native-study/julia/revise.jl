# Compare native syntax with line information removed, so a comment-only
# edit or a moved method does not force a new model instance.
without_lines(x) = x
without_lines(x::Expr) = Expr(x.head, map(without_lines, filter(a -> !(a isa LineNumberNode), x.args))...)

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
    dependency_changed = edges != model.NATIVE_DEPENDENCIES[]
    # Lower the entire edit before installing methods in the live module.
    methods = [NativeCells.body_method(cell, names, refs) for cell in changed]
    for method in methods
        Meta.lower(model, method).head === :error && error("Invalid edited Julia method")
    end
    foreach(method -> Core.eval(model, method), methods)
    model.NATIVE_DEPENDENCIES[] = edges
    return model, length(changed), dependency_changed, false
end
