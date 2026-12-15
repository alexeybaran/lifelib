# Replace body methods on the existing Projection type when the cell interface is unchanged.
function extract_bodies(source)
    model = Meta.parseall(source)
    cells = Dict{Symbol,Cells.CellDef}()
    function strip!(expr)
        expr isa Expr || return
        if expr.head === :macrocall && first(expr.args) === Symbol("@cell")
            fn = last(expr.args)
            cell = Cells.parse_cell(fn)
            cells[cell.name] = cell
            fn.args[2] = nothing
            return
        end
        foreach(strip!, expr.args)
    end
    strip!(model)
    return Base.remove_linenums!(model), cells
end

function revise_bodies!(model, before, after)
    old_interface, old = extract_bodies(before)
    new_interface, new = extract_bodies(after)
    old_interface == new_interface || return nothing
    ctx = Cells.Ctx(model, :Projection, Set([:idx]), Set{Symbol}(),
                    Set(keys(new)), Set(fieldnames(model.Refs)))
    methods = Expr[]
    for (name, cell) in new
        old_body = Base.remove_linenums!(deepcopy(old[name].body))
        body = Base.remove_linenums!(deepcopy(cell.body))
        old_body == body && continue
        locals = Cells.assigned!(Set{Symbol}(cell.args), body)
        resolved = Cells.tx(body, ctx, locals)
        params = [:($arg::$typ) for (arg, typ) in zip(cell.args, cell.argtypes)]
        push!(methods, :(function $(Cells.bodyname(cell))(self::ProjectionItem, $(params...))::$(cell.rettype)
                             $resolved
                         end))
    end
    for method in methods
        Core.eval(model, method)
    end
    return length(methods)
end
