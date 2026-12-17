using Profile
function allocation_probe(run)
    run()
    Profile.Allocs.clear()
    Profile.Allocs.@profile sample_rate=0.01 run()
    results = Profile.Allocs.fetch()
    sites = Dict{String,Int}()
    for alloc in results.allocs
        path = [string(f.func,"@",basename(String(f.file)),":",f.line) for f in alloc.stacktrace if endswith(String(f.file),".jl") && (occursin("Cells",String(f.file)) || occursin("main.jl",String(f.file)) || occursin("ulsg",String(f.file)) || occursin("revision",String(f.file)))]
        key=string(alloc.type," ",join(first(path,5), " <- "))
        sites[key]=get(sites,key,0)+alloc.size
    end
    for hit in first(sort(collect(sites);by=last,rev=true),15)
        println(stderr, hit)
    end
    exit()
end
