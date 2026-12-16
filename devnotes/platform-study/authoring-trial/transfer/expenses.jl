fee_by_amount(x::Float64)::Float64 = 0.1875 * x
function expenses(active::Float64, acq::Float64, count::Float64, maint::Float64, inflation::Float64, lives::Float64)::Float64
    active == 0 && return 0.0
    return acq * count + maint / 12 * inflation * lives + fee_by_amount(lives)
end
for line in eachline(stdin)
    println(expenses(parse.(Float64, split(line))...))
    flush(stdout)
end
