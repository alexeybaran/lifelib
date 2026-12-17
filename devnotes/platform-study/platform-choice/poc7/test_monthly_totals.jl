using Test
include("j_experiment_sum.jl")
@testset "Monthly output order and worker separation" begin
    for (m, q, n) in [(7, 3, 1), (17, 4, 4), (735, 22, 4)]
        expected = zeros(m,q,n)
        actual = zeros(q,m,n)
        for w in 1:n
            a = WorkerTotals(expected,w)
            b = MonthlyTotals(actual,w)
            @test all(size(a,d) == size(b,d) for d in 1:3)
            for i in 1:5, t in 1:(m-i), c in 1:q
                x = (-1.0)^i * (100w + c) / (t + i)
                a[t,c,1] = x
                b[t,c,1] = x
            end
            @test_throws BoundsError b[1,1,2] = 0.0
            @test_throws BoundsError b[m+1,1,1] = 0.0
            @test_throws BoundsError b[1,q+1,1] = 0.0
        end
        @test expected == permutedims(actual,(2,1,3))
        @test dropdims(sum(expected; dims=3); dims=3) ==
              permutedims(dropdims(sum(actual; dims=3); dims=3))
    end
end
