# Round 2: how many cell values does a request for net_cf alone evaluate (Julia translation)?
include(ARGS[1])
p = Proj(); global total = 0; global months = 0; global bytes = 0
for point in 0:length(D_point_id.a)-1
    reset!(p, point)
    n = C_proj_len(p)
    for t in 0:n-1; C_net_cf(p, t); end
    global months += n
    for f in fieldnames(Proj)
        s = String(f)
        startswith(s, "h_") || continue
        h = getfield(p, f)
        global total += h isa Bool ? Int(h) : count(h)
    end
end
for f in fieldnames(Proj); x = getfield(p, f); global bytes += x isa Array ? sizeof(x) : 8; end
println("net_cf only: $total cell values over $months policy-months = $(round(total/months, digits=1)) per policy-month; item size $(round(bytes/2^20, digits=2)) MB")
t = minimum(1:20) do _; @elapsed for point in 0:22; reset!(p, point); end; end
println("reset! of one item: $(round(t/23*1e6, digits=1)) us")
