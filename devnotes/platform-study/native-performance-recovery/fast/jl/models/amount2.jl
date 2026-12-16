function fee_by_amount(x::Float64)::Float64
    return 0.02 * x
end

function expense_fee(t::Int)::Float64
    return t >= 2 ? fee_by_amount(premiums(t - 2)) : 0.0
end
