using SHA

function method(expr, name)
    matches = Expr[]
    function find(node)
        node isa Expr || return
        if node.head === :function
            signature = node.args[1]
            call = signature isa Expr && signature.head === :(::) ? signature.args[1] : signature
            if call isa Expr && call.head === :call && call.args[1] === name
                push!(matches, node)
            end
        end
        foreach(find, node.args)
    end
    find(expr)
    return matches
end

function extract(text, name)
    return only(method(Meta.parseall(text), name))
end

function source_text(code)
    return sprint(io -> Base.show_unquoted(io, Base.remove_linenums!(deepcopy(code))))
end

function build_overlay(fast_file, donor_file, edit_file, output)
    fast = read(fast_file, String)
    donor = read(donor_file, String)
    selected = read(edit_file, String)
    base = extract(donor, :expenses)
    stock = extract(fast, :expenses)
    function_body(fn) = Base.remove_linenums!(deepcopy(fn.args[2])).args
    before = function_body(base)
    before == function_body(stock) || error("the authored base expense body diverges from the tuned body")
    fee = extract(selected, :expense_fee)
    fee.args[1] == :(expense_fee(t::Int)::Float64) || error("expected an ordinary typed expense fee")
    statement = only(function_body(fee))
    statement isa Expr && statement.head === :return || error("expected a single native fee return")
    guard = only(statement.args)
    guard isa Expr && guard.head === :if && length(guard.args) == 3 && guard.args[3] === 0.0 ||
        error("expected a guarded expense addition")
    condition = guard.args[1]
    condition isa Expr && condition.head === :call && length(condition.args) == 3 &&
        condition.args[1:2] == [:>=, :t] && condition.args[3] isa Int && condition.args[3] >= 0 ||
        error("expected a nonnegative literal month guard")
    lag = condition.args[3]
    expression = guard.args[2]
    expression isa Expr && expression.head === :call || error("expected a native fee expression")
    expression.args[1] === :fee_by_amount || error("expected a call to the native fee helper")
    definition = extract(selected, :fee_by_amount)
    definition.args[1] == :(fee_by_amount(x::Float64)::Float64) || error("expected Float64 fee helper")
    helper = source_text(definition) * "\n\n"
    premium = only(expression.args[2:end])
    premium == :(premiums(t - $lag)) || error("premium dependency differs from the guard's proven month")
    edited = deepcopy(stock)
    previous = only(last(before).args)
    edited.args[2] = Expr(:block, before[1:end-1]..., :(return $previous + $guard))
    region = r"(?ms)^    @cell function expenses\(.*?^    end(?=\r?$)"
    length(collect(eachmatch(region, fast))) == 1 || error("tuned expense source location changed")
    adapted = replace(fast, region => "    @cell " * source_text(edited))
    anchor = "@space Projection(idx) begin"
    length(split(adapted, anchor)) == 2 || error("tuned projection source location changed")
    adapted = replace(adapted, anchor => helper * anchor)
    write(output, adapted)
    println((; target=:expenses, lag, authored_sha256=bytes2hex(sha256(selected)),
              generated_sha256=bytes2hex(sha256(adapted)), helper, source=source_text(edited)))
end

length(ARGS) == 4 || error("expected original fast source, authored source, revision and output")
build_overlay(ARGS...)
