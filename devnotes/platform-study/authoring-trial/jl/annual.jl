function is_wd_year(t::Int)::Bool
    if !is_active(t)
        return false
    end
    first = t_of_month(12 * (policy_year(t) - 1))
    if first < t_entry() && wd_this_year_init()
        return true
    end
    for u in max(t_entry(), first):(min(first + 12, proj_len()) - 1)
        if is_wd_taken(u)
            return true
        end
    end
    return false
end
