# Capture original syntax before macro expansion. Two roots, six explicit monthly inputs.
const roots = (:premiums, :expenses)
const boundary = (:is_active,:duration_mth,:av_pp,:pols_if,:inflation_factor,:premium_pp)
const assumptions = (:expense_acq,:expense_maint,:expense_av_rate)

function compile_slice(source; export_edit=false)
    cells = Dict{Symbol,Expr}()
    function collect_cells(node)
        node isa Expr || return
        if node.head == :macrocall && node.args[1] == Symbol("@cell")
            fn = node.args[end]
            sig, result = fn.args[1].args
            name = first(sig.args)
            if name in roots
                sig.args[2:end] == [:t] && result == :Float64 || error("signature $sig")
                haskey(cells,name) && error("overload $name")
                cells[name] = fn.args[2]
            end
        else
            foreach(collect_cells, node.args)
        end
    end
    collect_cells(Meta.parseall(source; filename="va.jl"))
    edges = Tuple{Symbol,Symbol,Int,Int}[]
    function bind(node, owner, guard=0)
        node in assumptions && return :(r.$node)
        node isa Expr || return node
        if node.head == :if && node.args[1] isa Expr
            c = node.args[1]
            if c.head == :call && c.args[1:2] == [:>=,:t] && c.args[3] isa Int
                return Expr(:if, c, bind(node.args[2], owner, max(guard,c.args[3])),
                            bind(node.args[3], owner, guard))
            end
        elseif node.head == :call
            target = first(node.args)
            if target in boundary
                node.args[2:end] == [:t] || error("boundary arity or offset $node")
                i = findfirst(==(target), boundary)
                read = :(x[t+1,$i,row])
                return i == 1 ? :(Bool($read)) : i == 2 ? :(Int($read)) : read
            elseif target in roots
                at = only(node.args[2:end])
                lag = at == :t ? 0 :
                    at isa Expr && at.head == :call && at.args[1:2] == [:-,:t] ?
                    at.args[3] : error("unsupported time $at")
                lag isa Int && 0 <= lag <= guard || error("unsafe read $node")
                push!(edges, (owner, target, -lag, guard))
                return :($(Symbol(:get_,target))($at))
            end
            target in (:!, :*, :/, :+, :(==), :>=) || error("unsupported $node")
        elseif node.head == :(=) && node.args[1] == :t
            error("time mutated")
        elseif !(node.head in (:block,:if,:return,:(=)))
            error("unsupported expression $node")
        end
        Expr(node.head, (bind(a,owner,guard) for a in node.args)...)
    end
    bodies = Dict(name=>bind(cells[name], name) for name in roots)
    if export_edit
        ret = last(cells[:expenses].args)
        ret.head == :return || error("expected return")
        plus = only(ret.args)
        plus.head == :call && plus.args[1] == :+ && length(plus.args) == 3 || error("expected add")
        delta = last(plus.args)
        reader, target, off, guard = only(edges)
        reader == :expenses && target == :premiums && guard == -off || error("wrong edge")
        delta == :(t >= $guard ? 0.01 * premiums(t - $guard) : 0.0) || error("unsupported delta $delta")
        return delta
    end
    widths = Dict(n=>1+maximum((-o for (_,v,o,_) in edges if v==n);init=0) for n in roots)
    order = Symbol[]
    while length(order) < length(roots)
        ready = [n for n in roots if !(n in order) &&
                 all(u != n || o < 0 || v in order for (u,v,o,_) in edges)]
        isempty(ready) && error("instantaneous cycle")
        append!(order, ready)
    end
    println("edges(reader,source,offset,min_t)=",edges," widths=",widths," order=",order)
    defs, step = Expr(:block), Expr(:block)
    for n in order
        i = findfirst(==(n),roots)
        buf, get, calc = Symbol(:ring_,n), Symbol(:get_,n), Symbol(:calc_,n)
        w = widths[n]
        push!(defs.args, :($buf = zeros($w)))
        push!(defs.args, :($get(t::Int) = $buf[1+mod(t,$w)]))
        push!(defs.args, :(function $calc(t::Int)::Float64
            $(bodies[n])
        end))
        push!(step.args, :(out[t+1,$i,row] = $buf[1+mod(t,$w)] = $calc(t)))
    end
    quote
        function worker!(out,x,r)
            for row in axes(x,3)
                $defs
                for t in 0:size(x,1)-1
                    $step
                end
            end
            nothing
        end
    end
end
