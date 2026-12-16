import PilotCore: Cells

# Reuse PilotCore's typed cache layout, item pool and reset protocol.
function recursive_report(m, continuous, discrete, data, refs)
    # Release workers run in a private Julia process. Keep all recursive cycles memoized.
    Cells.INLINE_LIMIT[] = 2
    decls = Expr(:block)
    for c in sort!(collect(values(m.DEFINITIONS)); by=c->c.name)
        args = [:($k::Int) for k in c.keys]
        push!(decls.args, :(@cell function $(c.name)($(args...))::$(c.result)
            $(c.body)
        end))
    end
    Core.eval(m, :(const Cells = $Cells))
    Core.eval(m, :(using .Cells))
    writes = Expr[]
    for (field, columns) in ((:values, continuous), (:discrete, discrete))
        for (index, col) in enumerate(columns)
            name, extra... = col
            args = map(extra) do a
                isnothing(tryparse(Int,a)) ? getproperty(refs,Symbol(a)) : parse(Int,a)
            end
            push!(writes, :(for t in 0:h-1
                $field[t+1,$index,i] = $(Symbol(name))(it,t,$(args...))
            end))
        end
    end
    code = quote
        $(m.EDIT_HELPERS...)
        @space Projection(idx) $decls
        @model Model Projection(1)
        function report!(model, values, discrete, ids, i, row)
            it = Cells.space_item(model, Val(:Projection), row)
            h = proj_len(it)
            0 <= h <= size(values, 1) || error("invalid projection length")
            ids[i] = point_id(it)
            $(writes...)
            Cells.release!(model, Val(:Projection))
            nothing
        end
    end
    return code, () -> m.Model(refs, data)
end

# Same last-argument reuse as the handover's PowM. Compare signed zero exactly.
@inline function cached_power(p, site, x::Float64, y::Union{Float64,Int})
    b = Float64(y)
    (isfinite(x) && isfinite(b) && b == y) || return x^y
    a0,b0,v = p.powers[site]
    if !(isequal(x,a0) && isequal(b,b0))
        v = x^y
        p.powers[site] = (x,b,v)
    end
    return v
end
