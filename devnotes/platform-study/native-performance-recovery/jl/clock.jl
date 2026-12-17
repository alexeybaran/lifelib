# A small abstract domain for integer clock arithmetic. Floating-point
# arithmetic and the actual calendar expressions execute as authored.
struct ClockBound
    terms::Dict{Symbol,Rational{Int}}
    low::Rational{Int}
    high::Rational{Int}
end

ClockBound(x::Int) = ClockBound(Dict{Symbol,Rational{Int}}(), x, x)
ClockBound(name::Symbol) = ClockBound(Dict(name => 1//1), 0, 0)
exact(x::ClockBound) = isempty(x.terms) && x.low == x.high && denominator(x.low) == 1

function shift_bound(a::ClockBound, b::ClockBound)
    terms = mergewith(+, a.terms, b.terms)
    filter!(entry -> !iszero(last(entry)), terms)
    return ClockBound(terms, a.low + b.low, a.high + b.high)
end

function scale_bound(a::ClockBound, k)
    terms = Dict{Symbol,Rational{Int}}(name => k * value for (name,value) in a.terms if !iszero(k))
    lo, hi = minmax(k * a.low, k * a.high)
    return ClockBound(terms, lo, hi)
end

function single_return(def)
    statements = filter(x -> !(x isa LineNumberNode), def.body.args)
    length(statements) == 1 || return nothing
    statement = only(statements)
    statement isa Expr && statement.head === :return || return nothing
    return only(statement.args)
end

function clock_bound(node, environment, defs; expanding=Set{Symbol}())
    node isa Int && return ClockBound(node)
    if node isa Symbol
        value = get(environment, node, nothing)
        return value isa Int ? ClockBound(value) : value isa ClockBound ? value : nothing
    end
    node isa Expr && node.head === :call || return nothing
    callee, args... = node.args
    exprs = map(a -> clock_bound(a, environment, defs; expanding), args)
    any(isnothing, exprs) && return nothing
    if callee === :+ && length(exprs) == 2
        return shift_bound(exprs...)
    elseif callee === :- && length(exprs) in (1, 2)
        return length(exprs) == 1 ? scale_bound(only(exprs), -1) :
               shift_bound(exprs[1], scale_bound(exprs[2], -1))
    elseif callee === :* && length(exprs) == 2
        a, b = exprs
        exact(a) && return scale_bound(b, a.low)
        exact(b) && return scale_bound(a, b.low)
    elseif callee in (:fld, :mod) && length(exprs) == 2
        a, divisor = exprs
        if exact(divisor) && divisor.low > 0
            d = numerator(divisor.low)
            if exact(a)
                return ClockBound(getfield(Base, callee)(numerator(a.low), d))
            end
            return callee === :mod ? ClockBound(Dict{Symbol,Rational{Int}}(), 0, d - 1) :
                scale_bound(ClockBound(a.terms, a.low - d + 1, a.high), 1//d)
        end
    elseif haskey(defs, callee)
        def = defs[callee]
        def.result === :Int || return nothing
        # A scalar policy-invariant Cell can be cancelled symbolically. Its
        # numeric value is irrelevant to a relative-time proof.
        isempty(args) && return ClockBound(Symbol(:invariant_, callee))
        callee in expanding && return nothing
        expression = single_return(def)
        expression === nothing && return nothing
        inner = copy(environment)
        merge!(inner, Dict(zip(def.keys, exprs)))
        push!(expanding, callee)
        output = clock_bound(expression, inner, defs; expanding)
        delete!(expanding, callee)
        return output
    end
    return nothing
end

function offsets_for(node, environment, defs)
    bound = clock_bound(node, environment, defs)
    bound === nothing && return nothing
    bound.terms == Dict(:logical_month => 1//1) || return nothing
    return (ceil(Int, bound.low), floor(Int, bound.high))
end

# For a nonempty integer range, max can only increase the lower
# endpoint and min can only decrease the upper endpoint.
function induction_bound(range, env, defs)
    Meta.isexpr(range, :call, 3) && range.args[1] === :(:) || return nothing
    function endpoint(x, op)
        if Meta.isexpr(x, :call, 3) && x.args[1] === :- && x.args[3] isa Int
            value = endpoint(x.args[2], op)
            return isnothing(value) ? nothing : shift_bound(value, ClockBound(-x.args[3]))
        end
        if Meta.isexpr(x, :call) && x.args[1] === op
            for arg in x.args[2:end]
                value = clock_bound(arg, env, defs)
                if !isnothing(value) && value.terms == ClockBound(:logical_month).terms
                    return value
                end
            end
        end
        return clock_bound(x, env, defs)
    end
    lo = endpoint(range.args[2], :max)
    hi = endpoint(range.args[3], :min)
    (isnothing(lo) || isnothing(hi) || lo.terms != hi.terms || lo.low > hi.high) && return nothing
    ClockBound(lo.terms, lo.low, hi.high)
end

# Earlier conditional returns may specialize a base case. Only traverse
# side-effect-free guard prefixes with no reads of the predecessor.
function recurrence_start(body, key, name, exits)
    calls_self(x) = x isa Expr && ((x.head === :call && first(x.args) === name) ||
                                    any(calls_self, x.args))
    for guard in body.args
        guard isa LineNumberNode && continue
        Meta.isexpr(guard, :if, 2) && exits(guard.args[2]) && !calls_self(guard) || return nothing
        test = guard.args[1]
        if Meta.isexpr(test, :call, 3) && test.args[1] === :<= &&
                test.args[2] === key && test.args[3] isa Int
            return test.args[3]
        end
    end
    nothing
end
