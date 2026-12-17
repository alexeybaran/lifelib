"""Load SEC product tables into the revision's native Data layout."""
module CSVBook

# Quoted fields can contain commas, embedded newlines and doubled quotes.
function table(dir, name)
    path = joinpath(dir, name * ".csv")
    text = read(path, String)
    header = String[]
    fields = String[]
    rows = Dict{String,String}[]
    pos = startswith(text, '\ufeff') ? nextind(text, 1) : 1
    while pos <= lastindex(text)
        m = match(r"\G(?:\"((?:[^\"]|\"\")*)\"|([^\",\r\n]*))(,|\r?\n|\z)", text, pos)
        isnothing(m) && error("invalid CSV at byte $pos in $path")
        push!(fields, isnothing(m[1]) ? m[2] : replace(m[1], "\"\"" => "\""))
        pos += sizeof(m.match)
        m[3] == "," && pos <= lastindex(text) && continue
        m[3] == "," && push!(fields, "")
        if isempty(header)
            allunique(fields) && all(!isempty, fields) || error("invalid header in $path")
            header = copy(fields)
        elseif length(fields) != 1 || !isempty(only(fields))
            length(fields) == length(header) || error("invalid field count in $path")
            push!(rows, Dict(zip(header, fields)))
        end
        empty!(fields)
    end
    isempty(header) && error("empty CSV: $path")
    return rows
end

function number(s)
    v = parse(Float64, s)
    isfinite(v) || error("non-finite CSV input $s")
    return v
end
function integer(s)
    n = tryparse(Int, s)
    return isnothing(n) ? Int(number(s)) : n
end
flag(s) = Int(parse(Bool, lowercase(s)))
bounds(rows, col) = extrema(integer(r[col]) for r in rows)

function unique_rows(rows, cols...)
    allunique(Tuple(r[c] for c in cols) for r in rows) || error("duplicate CSV keys $cols")
    return rows
end

function flags!(d, points, column, prefix, options; suffix="", ending="")
    for option in options
        d[Symbol("is_", prefix, lowercase(option), suffix)] =
            Int[p[column] == option * ending for p in points]
    end
    all(p -> any(x -> p[column] == x * ending, options), points) ||
        error("unknown value in $column")
end

# SEC arrays use schedule zero for a missing lookup. Reserve its storage
# at Julia index 1. Policy vectors hold the original one-based schedule IDs.
function schedules!(d, field, points, rows, key; pointkey=key, ordered=false)
    ids = unique(key(r) for r in rows)
    ordered || sort!(ids)
    index = Dict(k => i for (i,k) in enumerate(ids))
    d[field] = Int[index[pointkey(p)] for p in points]
    return index
end

function ages!(d, points, rows; coi=false, va=false)
    key(r) = coi ? (r["sex"],r["rate_class"]) : r["sex"]
    ids = schedules!(d, coi ? :coi_schedule : :mort_schedule, points, rows, key)
    lo, hi = bounds(rows,"age")
    base = va ? max(0,lo) : 0
    limit = va ? d[:read_last_age] : hi
    n = length(ids)+1
    firsts = fill(hi,n)
    lasts = zeros(Int,n)
    firsts[1] = Int(va)
    values = fill(NaN,n,max(0,limit-base+1))
    seen = Set{Tuple{Int,Int}}()
    for r in rows
        i = ids[key(r)]+1
        a = integer(r["age"])
        (i,a) in seen && error("duplicate age $a in schedule $(i-1)")
        push!(seen,(i,a))
        firsts[i] = min(firsts[i],a)
        lasts[i] = max(lasts[i],a)
        if base <= a <= limit
            values[i,a-base+1] = number(r[coi ? "coi_rate_guar_ann" : "mort_rate"])
        end
    end
    d[coi ? :coi_rate_first_ages : :mort_age_firsts] = firsts
    d[coi ? :coi_rate_last_ages : :mort_age_lasts] = lasts
    d[coi ? :coi_rate_array : :mort_table_array] = values
    if va
        d[:mort_age_base], d[:mort_last_age] = base, hi
    end
end

function series(rows, key, column, last)
    values = fill(NaN,last+1)
    for r in rows
        i = integer(r[key])+1
        isnan(values[i]) || error("duplicate $key in $column")
        values[i] = number(r[column])
    end
    return values
end

# Each scenario's steps apply through the month before the next change.
function scenarios!(d, points, rows, last, columns; va=false, returns=false)
    prefix = returns ? "return" : va ? "rate" : "scenario"
    field = va ? Symbol(prefix,"_scenario_number") : :scenario_number
    ids = schedules!(d, field, points, rows, r -> r["scenario_id"])
    dims = returns ? (length(ids)+1,d[:read_last_sub_id]+1) : (length(ids)+1,)
    firsts = fill(last+1,dims)
    arrays = [fill(NaN,dims...,last+1) for c in columns]
    seen = Set()
    for r in sort(rows; by=r -> integer(r["t"]), rev=true)
        i = ids[r["scenario_id"]]+1
        idx = returns ? (i,integer(r["sub_id"])+1) : (i,)
        t = integer(r["t"])
        (idx,t) in seen && error("duplicate scenario step $(idx) at $t")
        push!(seen,(idx,t))
        returns && !(2 <= idx[2] <= dims[2]) && continue
        stop = firsts[idx...]
        start = max(0,t)
        start <= last || continue
        for (c,a) in zip(columns,arrays)
            a[idx...,start+1:stop] .= number(r[c])
        end
        firsts[idx...] = start
    end
    va || (firsts[1] = 0)
    d[Symbol(prefix,"_first_mths")] = firsts
    for (c,a) in zip(columns, arrays)
        d[Symbol(returns ? "return" : c,"_array")] = a
    end
end

function transactions!(d, points, rows, last; va=false)
    key = va ? "txn_id" : "wd_schedule_id"
    ids = schedules!(d, va ? :txn_number : :wd_schedule_number, points, rows, r -> r[key])
    unique_rows(rows,key,"t")
    for col in (va ? ["prem_amount","wd_amount"] : ["wd_amount"])
        a = zeros(length(ids)+1,last+1)
        a[1,:] .= NaN
        for r in rows
            t = integer(r["t"])
            0 <= t <= last && (a[ids[r[key]]+1,t+1] = number(r[col]))
        end
        d[Symbol(col,"_array")] = a
    end
end

function charges!(d, points, rows; va=false)
    key, year = va ? ("cdsc_schedule","completed_years") : ("schedule","contract_year")
    ids = va ? schedules!(d,:cdsc_number,points,rows,r -> r[key]) :
               Dict("initial"=>1,"renewal"=>2)
    last = va ? d[:read_last_mth] ÷ 12 : bounds(rows,year)[2]
    values = fill(NaN,length(ids)+1,last+1)
    lasts = zeros(Int,length(ids)+1)
    for r in unique_rows(rows,key,year)
        i = ids[r[key]]+1
        y = integer(r[year])
        lasts[i] = max(y,lasts[i])
        0 <= y <= last && (values[i,y+1] = number(r["surr_charge_rate"]))
    end
    d[va ? :cdsc_last_years : :surr_charge_last_years] = lasts
    d[va ? :surr_charge_rate_array : :surr_charge_array] = values
end

function myga!(d, points, dir)
    flags!(d,points,"mgsv_wd_convention","wd_",["gross","net_of_charges"])
    flags!(d,points,"renewal_architecture","",["rollover","annual_redeclare"])
    flags!(d,points,"free_wd_rule","",["pct_av","interest_only"])
    flags!(d,points,"mva_family","",["linear_duration","geometric","declared_differential"])
    flags!(d,points,"mva_cap_rule","cap_",["none","sym_sc","min_sc_interest","asym_sc_snfl","gmir_floor"])
    ages!(d,points,table(dir,"mort_table"))
    charges!(d,points,table(dir,"surr_charge_table"))
    caps = table(dir,"surr_charge_age_cap")
    lo,hi = bounds(caps,"age")
    d[:surr_charge_age_cap_first],d[:surr_charge_age_cap_last] = lo,hi
    d[:surr_charge_age_cap_array] = series(caps,"age","surr_charge_cap",hi)
    factors = table(dir,"mva_factor_table")
    last = d[:mva_factor_last_year] = bounds(factors,"years_remaining")[2]
    d[:mva_factor_array] = hcat(series(factors,"years_remaining","factor_lo",last),
                                series(factors,"years_remaining","factor_hi",last))
    rates = table(dir,"rate_scenario")
    wd = table(dir,"withdrawal_table")
    d[:scenario_last_mth] = clamp(bounds(rates,"t")[2],0,1321)
    d[:wd_last_mth] = clamp(bounds(wd,"t")[2],0,1321)
    scenarios!(d,points,rates,d[:scenario_last_mth],["mva_ref_yield","market_rate"])
    transactions!(d,points,wd,d[:wd_last_mth])
end

function funds!(d, points, rows)
    ids = schedules!(d,:fund_set_number,points,rows,r -> r["fund_set"]; ordered=true)
    n = length(ids)+1
    width = d[:read_last_sub_id]+1
    count = d[:fund_sub_count] = zeros(Int,n)
    highest = d[:fund_sub_id_last] = zeros(Int,n)
    sub = d[:fund_sub_ids] = fill(-1,n,width-1)
    held = d[:fund_held] = zeros(Int,n,width)
    alloc = d[:alloc_array] = fill(NaN,n,width)
    expense = d[:fund_expense_array] = fill(NaN,n,width)
    for r in rows
        i = ids[r["fund_set"]]+1
        j = integer(r["sub_id"])
        1 <= j < width || error("invalid subaccount $j")
        held[i,j+1] == 0 || error("duplicate subaccount $j")
        count[i] += 1
        highest[i] = max(highest[i],j)
        sub[i,count[i]] = j
        held[i,j+1] = 1
        alloc[i,j+1] = number(r["alloc"])
        expense[i,j+1] = number(r["fund_expense"])
    end
    initial = d[:sa_pp_init_array] = zeros(length(points),width)
    initial[:,1] .= NaN
    for (i,p) in enumerate(points), j in 1:width-1
        s = get(p,"sa_pp_init_$j","")
        isempty(s) || (initial[i,j+1] = number(s))
    end
end

function bands!(d, points, rows)
    ids = schedules!(d,:gawa_grid_number,points,rows,r -> r["gawa_grid"];
                     pointkey=p -> p["glwb_option"])
    limit = d[:read_last_age]
    values = d[:gawa_pct_array] = zeros(length(ids)+1,limit+1)
    values[1,:] .= NaN
    lasts = d[:gawa_last_band] = zeros(Int,length(ids)+1)
    for r in sort(unique_rows(rows,"gawa_grid","age_from"); by=r -> integer(r["age_from"]))
        i = ids[r["gawa_grid"]]+1
        age = integer(r["age_from"])
        lasts[i] = age
        age <= limit && (values[i,age+1:end] .= number(r["gawa_pct"]))
    end
    zero = d[:gawa_pct_zero_by_point] = zeros(Int,length(points))
    for (i,p) in enumerate(points)
        duration = integer(p["duration_mth"])
        duration > 0 || continue
        age = integer(p["age_at_entry"])
        stop = age + (duration-1) ÷ 12
        zero[i] = any(iszero,@view values[ids[p["glwb_option"]]+1,age+1:stop+1])
    end
end

function va!(d, points, dir)
    # Maximum coordinates of the SEC model's read domain, independent of book size.
    last = d[:read_last_mth] = 1141
    d[:read_last_age], d[:read_last_sub_id] = 120,9
    flags!(d,points,"glwb_stepup_basis","stepup_",["annual","highest_quarterly"]; ending="_CV")
    flags!(d,points,"gmdb_option","gmdb_",["rollup","ratchet","basic"])
    flags!(d,points,"fee_reset_rule","fee_reset_",["none","quinquennial","vix"])
    flags!(d,points,"rollup_rule","rollup_",["fixed","cmt_linked"])
    ages!(d,points,table(dir,"mort_table"); va=true)
    funds!(d,points,table(dir,"fund_table"))
    bands!(d,points,table(dir,"gawa_pct_table"))
    scenarios!(d,points,table(dir,"return_scenario_sec"),last,["gross_return"]; va=true, returns=true)
    scenarios!(d,points,table(dir,"rate_scenario_sec"),last,["vix_sq","cmt10"]; va=true)
    charges!(d,points,table(dir,"cdsc_table"); va=true)
    transactions!(d,points,table(dir,"transaction_table"),last; va=true)
end

function ulsg!(d, points, dir)
    flags!(d,points,"premium_type","",["LEVEL","SINGLE","TEN_PAY"]; suffix="_premium")
    freq = Dict("A"=>1,"S"=>2,"Q"=>4,"M"=>12)
    d[:premium_freq] = [freq[p["premium_mode"]] for p in points]
    dp = [p["coi_rate_dp"] for p in points]
    d[:coi_rate_dp] = [isempty(s) ? -1 : integer(s) for s in dp]
    pin = [p["prem_persistency_override"] for p in points]
    d[:has_prem_persistency_override] = Int[!isempty(s) for s in pin]
    d[:prem_persistency_override] = [isempty(s) ? NaN : number(s) for s in pin]
    factors = unique_rows(table(dir,"class_factor_table"),"rate_class")
    classes = Dict(r["rate_class"] => number(r["factor"]) for r in factors)
    d[:class_factor] = [classes[p["rate_class"]] for p in points]
    charges = unique_rows(table(dir,"surr_charge_table"),"surr_charge_id")
    index = Dict(r["surr_charge_id"] => r for r in charges)
    schedules = [get(index,p["surr_charge_id"],nothing) for p in points]
    any(flag(p["has_surr_charge"]) == 1 && isnothing(s) for (p,s) in zip(points,schedules)) &&
        error("missing required surrender schedule")
    d[:has_surr_charge_schedule] = Int[!isnothing(r) for r in schedules]
    for (field,key) in ((:surr_charge_rate_max,"sc_per_1000_init"),(:surr_charge_runoff_years,"runoff_years"))
        d[field] = [isnothing(r) ? NaN : number(r[key]) for r in schedules]
    end
    ages!(d,points,table(dir,"coi_rates"); coi=true)
    corridor = table(dir,"corridor_factors")
    mort = table(dir,"mort_table")
    lapse = table(dir,"lapse_table")
    rop = table(dir,"rop_table")
    d[:corridor_age_first],d[:corridor_age_last] = bounds(corridor,"age")
    d[:mort_age_first],d[:mort_age_last] = bounds(mort,"age")
    d[:lapse_last_year] = bounds(lapse,"policy_year")[2]
    d[:corridor_factor_array] = series(corridor,"age","corridor_factor",d[:corridor_age_last])
    d[:mort_table_array] = series(mort,"age","mort_rate",d[:mort_age_last])
    d[:lapse_rate_array] = series(lapse,"policy_year","lapse_rate_ann",d[:lapse_last_year])
    last = d[:rop_last_anniv] = isempty(rop) ? 0 : bounds(rop,"anniversary")[2]
    d[:rop_ratio_array] = series(rop,"anniversary","refund_ratio",last)
    d[:rop_rate_array] = series(rop,"anniversary","exercise_rate",last)
    d[:rop_anniv_flags] = Int[!isnan(x) for x in d[:rop_rate_array]]
end

function load(m, root)
    fields = fieldnames(m.Data)
    product, derive! = if :fund_sub_count in fields
        "variable_annuity",va!
    elseif :coi_schedule in fields
        "guaranteed_ul",ulsg!
    elseif :guar_period in fields
        "fixed_deferred_annuity",myga!
    else
        error("unsupported CSV product")
    end
    dir = joinpath(root,product)
    points = table(dir,"model_point_table_sec")
    isempty(points) && error("empty policy table for $product")
    d = Dict{Symbol,Any}()
    derive!(d,points,dir)
    for k in fields
        haskey(d,k) && continue
        key = String(k)
        if k in (:free_wd_mva_exempt,:has_wd_init,:wd_this_year_init,:has_surr_charge,:rop_elected)
            d[k] = [flag(p[key]) for p in points]
        elseif fieldtype(m.Data,k) === Vector{Int}
            d[k] = [integer(p[key]) for p in points]
        elseif fieldtype(m.Data,k) === Vector{Float64}
            d[k] = [number(p[key]) for p in points]
        else
            error("missing CSV binding for $product.$k")
        end
    end
    allunique(d[:point_id]) || error("duplicate point IDs")
    return m.Data((d[k] for k in fields)...)
end

end
