| Feature of a formula | CI | IP | PA | Term | ULB | WOL | WP |
|---|---|---|---|---|---|---|---|
| Spaces (parameterised by) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) |
| Formulas (Cells) | 111 | 130 | 159 | 136 | 117 | 115 | 157 |
| References (non-formula names) | 49 | 46 | 27 | 47 | 40 | 48 | 50 |
| Formula code lines (no docstrings) | 656 | 883 | 982 | 715 | 498 | 725 | 1001 |
| sig: no argument | 64 | 81 | 101 | 86 | 64 | 72 | 79 |
| table or array lookup by computed index | 57 | 61 | 93 | 76 | 48 | 52 | 55 |
| min/max/abs/round/int on scalars | 44 | 54 | 75 | 45 | 44 | 41 | 68 |
| sig: t only | 35 | 39 | 29 | 38 | 47 | 36 | 64 |
| branch on an argument, parameter or local | 36 | 39 | 58 | 37 | 19 | 31 | 49 |
| pandas / numpy / math call | 30 | 37 | 48 | 43 | 29 | 29 | 32 |
| branch on a computed value (Python if on another variable) | 30 | 31 | 50 | 33 | 20 | 34 | 48 |
| raises an error on invalid data | 28 | 30 | 42 | 25 | 16 | 25 | 34 |
| reads the shared Data space through a Reference | 23 | 26 | 33 | 32 | 22 | 24 | 26 |
| loop or comprehension inside the formula | 18 | 28 | 49 | 24 | 17 | 18 | 27 |
| and/or on values | 20 | 22 | 31 | 23 | 10 | 17 | 24 |
| sig: arguments other than t | 4 | 7 | 19 | 7 | 3 | 4 | 9 |
| compares t with something other than 0 (entry month, horizon, anniversary) | 1 | 5 | 6 | 7 | 7 | 6 | 21 |
| self-recursive | 3 | 7 | 7 | 8 | 5 | 6 | 11 |
| reads another variable at t-1 | 1 | 5 | 3 | 7 | 4 | 6 | 18 |
| sig: t and another argument | 8 | 3 | 10 | 5 | 3 | 3 | 5 |
| reads a variable at a computed month (window, anniversary, entry month) | 0 | 0 | 7 | 2 | 3 | 6 | 14 |
| returns a table (DataFrame/Series) | 3 | 4 | 4 | 3 | 4 | 3 | 4 |
| stage argument (timing/kind): several values of one variable within a month | 3 | 2 | 3 | 2 | 3 | 3 | 5 |
| t used in arithmetic (duration, calendar, modulo) | 3 | 3 | 2 | 3 | 3 | 3 | 3 |
| reads a variable at t+k (backward recursion) | 1 | 2 | 4 | 1 | 1 | 2 | 2 |
| recursion on an argument other than t | 0 | 1 | 3 | 0 | 0 | 0 | 1 |
| branch on t only | 0 | 0 | 1 | 0 | 0 | 0 | 1 |
