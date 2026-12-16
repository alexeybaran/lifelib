function fee_by_amount(x::Float64)::Float64
    return 0.0175 * x
end

function expense_fee(t::Int)::Float64
    return t >= 5 ? fee_by_amount(premiums(t - 5)) : 0.0
end
