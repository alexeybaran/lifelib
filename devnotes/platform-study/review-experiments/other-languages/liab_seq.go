// Review experiment: the study's liability toy as one sequential loop per policy, in Go.
// Usage: go run liab_seq.go N S T THREADS [out.bin]
package main

import (
	"encoding/binary"
	"fmt"
	"math"
	"os"
	"strconv"
	"sync"
	"time"
)

var x uint64

func u() float64 {
	x = x*6364136223846793005 + 1442695040888963407
	return float64(x>>11) * (1.0 / 9007199254740992.0)
}
func fmax(a, b float64) float64 {
	if b > a {
		return b
	}
	return a
}
func fmin(a, b float64) float64 {
	if b < a {
		return b
	}
	return a
}

func scenario(p [5][]float64, rate []float64, T int) ([]float64, []float64) {
	n := len(p[0])
	infl := make([]float64, T+1)
	infl[0] = 1.0
	for t := 1; t <= T; t++ {
		infl[t] = infl[t-1] * 1.0016515813019202
	}
	cf := make([]float64, T+1)
	av := make([]float64, T+1)
	for i := 0; i < n; i++ {
		mort, scm, pols, avpp, guar, lapse0 := p[3][i], p[2][i], 1.0, p[0][i], p[1][i], p[4][i]
		for t := 1; t <= T; t++ {
			mort *= 1.001
			scm = fmax(scm-1.0, 0.0)
			scRate := 0.07 * scm / 84.0
			cred := fmax(guar, rate[t]-0.015)
			shortfall := fmax(rate[t]-cred-scRate, 0.0)
			lapseRate := fmin(lapse0*(1.0+20.0*shortfall), 1.0) / 12.0
			deaths := pols * mort
			lapses := (pols - deaths) * lapseRate
			expense := pols * 5.0 * infl[t]
			pols = pols - deaths - lapses
			avpp = avpp + float64(avpp*cred)/12.0
			// explicit float64() conversions stop Go from fusing multiply-add on platforms that allow it
			cf[t] += float64(deaths*avpp) + float64(float64(lapses*avpp)*(1.0-scRate)) + expense
			av[t] += float64(pols * avpp)
		}
	}
	disc, pv := 1.0, 0.0
	pvs := make([]float64, T)
	for t := 1; t <= T; t++ {
		disc = disc / (1.0 + rate[t]/12.0)
		pv = pv + float64(cf[t]*disc)
		pvs[t-1] = pv
	}
	return cf[1:], pvs
}

func main() {
	n, _ := strconv.Atoi(os.Args[1])
	s, _ := strconv.Atoi(os.Args[2])
	T, _ := strconv.Atoi(os.Args[3])
	threads, _ := strconv.Atoi(os.Args[4])
	x = 12345
	for i := 0; i < n; i++ {
		u()
		u()
	}
	sq3, sq12 := math.Sqrt(3.0), math.Sqrt(1.0/12.0)
	rates := make([][]float64, s)
	for k := range rates {
		rates[k] = make([]float64, T+1)
		r := 0.03
		rates[k][0] = r
		for t := 1; t <= T; t++ {
			z := (u() + u() + u() + u() - 2.0) * sq3
			r = r + 0.05*(0.03-r)/12.0 + 0.01*sq12*z
			rates[k][t] = r
		}
	}
	x = 777
	var p [5][]float64
	for c := range p {
		p[c] = make([]float64, n)
	}
	for i := 0; i < n; i++ {
		p[0][i] = 10000.0 + 90000.0*u()
		p[1][i] = 0.01 + 0.02*u()
		p[2][i] = float64(int64(u() * 84.0))
		p[3][i] = (0.0005 + 0.002*u()) / 12.0
		p[4][i] = 0.03 + 0.05*u()
	}
	cfs := make([][]float64, s)
	pvs := make([][]float64, s)
	best := 1e9
	for rep := 0; rep < 3; rep++ {
		t0 := time.Now()
		var wg sync.WaitGroup
		for w := 0; w < threads; w++ {
			wg.Add(1)
			go func(w int) {
				defer wg.Done()
				for k := w; k < s; k += threads {
					cfs[k], pvs[k] = scenario(p, rates[k], T)
				}
			}(w)
		}
		wg.Wait()
		best = math.Min(best, time.Since(t0).Seconds())
	}
	fmt.Printf("go-liab-seq N=%d S=%d T=%d threads=%d compute_s=%.4f ns_per_variable_value=%.3f\n", n, s, T, threads, best, best*1e9/(float64(n)*float64(s)*float64(T)*19))
	if len(os.Args) > 5 {
		f, _ := os.Create(os.Args[5])
		defer f.Close()
		for _, arr := range [][][]float64{cfs, pvs} {
			for _, v := range arr {
				binary.Write(f, binary.LittleEndian, v)
			}
		}
	}
}
