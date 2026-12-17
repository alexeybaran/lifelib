# Private report processes only. Queries keep the checked, fully memoized
# public methods. This variant reuses PilotCore's own projection item pool.
mutable struct SpaceWorker{D,M}
    data::D
    model::M
end

function checked_space_fallback(m, continuous, discrete, data, refs, months, reason)
    println(stderr, "PilotPool fallback: ", reason)
    bound = NativeCells.emit_cells(m.DEFINITIONS, m.EDIT_HELPERS, Set(fieldnames(typeof(refs))))
    Core.eval(m, bound)
    code = make_report(m, continuous, discrete)
    pushfirst!(code.args, :(const RECURSIVE_BACKEND = :PilotPool))
    return code, () -> Base.invokelatest(() -> NativeCells.Policy(data,refs,0,
                                            m.SCALAR_COUNTS,m.INDEXED_COUNTS,months))
end

# PilotCore's dense growth must never be driven by an unbounded identifier.
# Even with a proved schedule, check actual coordinates before slot arithmetic.
@inline function space_slot!(cache, first::Int, rest::Vararg{Int,N}) where N
    0 <= first < 4096 || throw(ArgumentError("unsupported dense key $first"))
    all(k -> 0 <= k < NativeCells.COMPACT_KEY_COUNT, rest) ||
        throw(ArgumentError("unsupported dense key $rest"))
    NativeCells.Cells.slot!(cache, first, rest...)
end

function space_declarations(m, refs)
    defs = copy(m.DEFINITIONS)
    helpers = Expr[]
    methods = m.EDIT_HELPERS
    names = [h.args[1].args[1].args[1] for h in methods]
    context = union(Set(keys(defs)), Set(fieldnames(typeof(refs))), Set([:data,:idx]))
    # A unique typed time helper becomes an ordinary native Cell. Non-time
    # helpers may stay functions only if they need no implicit item context.
    for (name, method) in zip(names, methods)
        signature, result = method.args[1].args
        if signature.args[2:end] == [:(t::Int)] && result in NativeCells.SCALARS &&
                count(==(name),names) == 1
            defs[name] = NativeCells.cell_def(method, method.args[2].args[1])
            push!(context, name)
        else
            push!(helpers, method)
        end
    end
    function external(x)
        x isa Symbol && return x in context
        x isa Expr && return any(external,x.args)
        false
    end
    any(h -> external(h.args[2]), helpers) && return nothing
    function oversized(x)
        x isa Expr || return false
        if x.head === :call && haskey(defs,first(x.args))
            args = x.args[2:end]
            length(args) == length(defs[first(x.args)].keys) || return true
            for (i,key) in enumerate(args)
                v = key isa Symbol && hasfield(typeof(refs),key) ? getproperty(refs,key) : key
                v isa Integer && !(0 <= v < (i == 1 ? 4096 : NativeCells.COMPACT_KEY_COUNT)) && return true
            end
        end
        any(oversized,x.args)
    end
    decls = Expr(:block)
    for c in sort!(collect(values(defs)); by=c->c.name)
        length(c.keys) <= 3 && !oversized(c.body) || return nothing
        args = [:($k::Int) for k in c.keys]
        push!(decls.args, :(@cell function $(c.name)($(args...))::$(c.result)
            $(c.body)
        end))
    end
    return decls, helpers
end

function space_report(m, continuous, discrete, data, refs, months)
    fallback(reason) = checked_space_fallback(m,continuous,discrete,data,refs,months,reason)
    0 <= months < 4096 || return fallback("horizon")
    declarations = space_declarations(m, refs)
    isnothing(declarations) && return fallback("key or helper context")
    decls, helpers = declarations
    # Prove the time/key graph independently of the demand implementation.
    # No scheduled step is installed. A genuine cycle must not enter the
    # unguarded recursive macro. Unknown dependencies use checked recursion.
    try
        scheduled_report(m, continuous, discrete, data, refs, months)
    catch ex
        ex isa ScheduleError || rethrow()
        return fallback(sprint(showerror, ex))
    end
    cells = NativeCells.Cells
    cells.INLINE_LIMIT[] = 2
    Core.eval(m, :(const Cells = $cells))
    Core.eval(m, :(const slot! = $space_slot!))
    Core.eval(m, :(using .Cells))
    writes = Expr[]
    for (field, columns) in ((:values, continuous), (:discrete, discrete))
        for (index, col) in enumerate(columns)
            name, extra... = col
            args = map(extra) do a
                key = tryparse(Int,a)
                isnothing(key) ? :(model.R.$(Symbol(a))) : key
            end
            push!(writes, :(for t in 0:h-1
                $field[t+1,$index,i] = $(Symbol(name))(it,t,$(args...))
            end))
        end
    end
    code = quote
        const RECURSIVE_BACKEND = :PilotCoreSpace
        $(helpers...)
        @space Projection(idx) $decls
        @model Model Projection(1)
        function report!(p, values, discrete, ids, i, row)
            # Pooled items retain their book. Never rekey an item from another
            # book when the independent alternate-input verifier swaps data.
            if p.model.D !== p.data
                p.model = Model(p.model.R,p.data)
            end
            model = p.model
            it = Cells.space_item(model, Val(:Projection), row)
            try
                h = proj_len(it)
                0 <= h <= size(values,1) || error("invalid projection length")
                ids[i] = point_id(it)
                $(writes...)
            finally
                Cells.release!(model, Val(:Projection))
            end
            nothing
        end
    end
    return code, () -> SpaceWorker(data, Base.invokelatest(() -> m.Model(refs,data)))
end
