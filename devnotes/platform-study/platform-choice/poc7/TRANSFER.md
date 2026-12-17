# MYGA transfer development measurements

Every row uses 11,200 policies, 16 fields and one worker. Times are the fastest of three warm passes in seconds. Recovery divides the control time by the converted time. H denotes the pinned control and F denotes the conversion. Each row is a separate pair.

| Build | Language | Mode | Order | H (s) | F (s) | F policies/s | Recovery |
|---|---|---|---|---:|---:|---:|---:|
| native | C# | Loop | HF | 1.4005 | 1.9454 | 5,757 | 72.0% |
| native | C# | Recursive | HF | 5.4571 | 8.0694 | 1,388 | 67.6% |
| native | Julia | Recursive | HF | 5.6730 | 10.2533 | 1,092 | 55.3% |
| native | Julia | Loop | HF | 1.3747 | 23.5154 | 476 | 5.8% |
| compact | C# | Loop | HF | 1.7375 | 1.8091 | 6,191 | 96.0% |
| compact | C# | Loop | FH | 1.6827 | 1.7798 | 6,293 | 94.5% |
| compact | C# | Recursive | HF | 7.7271 | 10.1535 | 1,103 | 76.1% |
| compact | C# | Recursive | FH | 8.3308 | 9.9736 | 1,123 | 83.5% |
| compact | Julia | Loop | HF | 1.2788 | 0.8348 | 13,416 | 153.2% |
| compact | Julia | Recursive | HF | 7.2504 | 9.5390 | 1,174 | 76.0% |
| compact | Julia | Loop | FH | 1.3693 | 0.9756 | 11,480 | 140.4% |
| compact (release JIT) | C# | Loop | HF | 2.0012 | 2.0556 | 5,448 | 97.4% |
| compact (release JIT) | C# | Loop | FH | 1.9573 | 2.1770 | 5,145 | 89.9% |
| inline (release JIT) | C# | Loop | HF | 1.8733 | 2.2218 | 5,041 | 84.3% |
| inline (release JIT) | C# | Loop | FH | 1.8419 | 1.7011 | 6,584 | 108.3% |
| inline (release JIT) | C# | Recursive | HF | 6.5429 | 9.4554 | 1,185 | 69.2% |
| memo | Julia | Recursive | HF | 8.0197 | 10.8875 | 1,029 | 73.7% |

These pairs are exploratory. The controls are unchanged across builds. Process order, background load and JIT state can affect individual pairs. The release JIT setting disables quick compilation of loops and enables tiered PGO and server GC for both .NET processes.

The first Julia loop control launch failed because its package depot did not include JSON. The failed attempt is retained. The successful retry used the existing control depot. The compact C# recursive wrapper exited with a shell error after writing both pairs during a script edit. Both worker processes in each pair exited successfully and their output and artifact checks passed.
