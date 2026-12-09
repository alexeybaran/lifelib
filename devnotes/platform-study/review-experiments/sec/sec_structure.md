| Feature of a formula | DIA | MYGA | FIA | ULSG | SPIA | IUL | RILA | Term | UL | VA | VUL | WholeLife |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Spaces (parameterised by) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) | 2 (Projection[idx]) |
| Formulas (Cells) | 247 | 235 | 276 | 221 | 168 | 270 | 283 | 93 | 189 | 331 | 246 | 167 |
| References (non-formula names) | 41 | 71 | 101 | 73 | 27 | 73 | 82 | 30 | 49 | 99 | 61 | 60 |
| Formula code lines (no docstrings) | 1666 | 1017 | 1409 | 900 | 937 | 1224 | 1645 | 315 | 750 | 1752 | 1127 | 728 |
| sig: no argument | 163 | 139 | 145 | 110 | 113 | 133 | 147 | 56 | 102 | 166 | 121 | 96 |
| table or array lookup by computed index | 142 | 119 | 114 | 88 | 103 | 113 | 128 | 43 | 84 | 144 | 100 | 80 |
| sig: t only | 43 | 79 | 104 | 97 | 32 | 109 | 91 | 33 | 77 | 132 | 87 | 66 |
| min/max/abs/round/int on scalars | 100 | 74 | 97 | 67 | 77 | 89 | 101 | 31 | 61 | 100 | 79 | 64 |
| branch on a computed value (Python if on another variable) | 57 | 53 | 81 | 48 | 34 | 75 | 74 | 17 | 37 | 99 | 51 | 41 |
| branch on an argument, parameter or local | 106 | 37 | 57 | 37 | 72 | 49 | 75 | 26 | 26 | 70 | 46 | 37 |
| pandas / numpy / math call | 75 | 39 | 60 | 51 | 57 | 57 | 58 | 22 | 46 | 72 | 57 | 39 |
| reads the shared Data space through a Reference | 45 | 49 | 48 | 37 | 34 | 49 | 51 | 15 | 35 | 57 | 42 | 30 |
| loop or comprehension inside the formula | 75 | 24 | 28 | 23 | 55 | 27 | 42 | 12 | 19 | 51 | 39 | 29 |
| raises an error on invalid data | 49 | 25 | 36 | 30 | 38 | 35 | 49 | 16 | 27 | 35 | 42 | 23 |
| and/or on values | 35 | 13 | 27 | 13 | 22 | 33 | 24 | 8 | 10 | 52 | 15 | 25 |
| sig: arguments other than t | 31 | 7 | 14 | 7 | 14 | 15 | 13 | 3 | 5 | 15 | 22 | 3 |
| sig: t and another argument | 10 | 10 | 13 | 7 | 9 | 13 | 32 | 1 | 5 | 18 | 16 | 2 |
| compares t with something other than 0 (entry month, horizon, anniversary) | 7 | 11 | 7 | 7 | 4 | 20 | 12 | 1 | 8 | 35 | 9 | 7 |
| returns a table (DataFrame/Series) | 8 | 11 | 11 | 18 | 5 | 14 | 6 | 5 | 14 | 12 | 15 | 4 |
| reads another variable at t-1 | 5 | 10 | 7 | 7 | 2 | 20 | 11 | 1 | 8 | 32 | 8 | 7 |
| stage argument (timing/kind): several values of one variable within a month | 4 | 10 | 14 | 7 | 2 | 7 | 21 | 1 | 5 | 14 | 13 | 2 |
| self-recursive | 6 | 10 | 8 | 8 | 5 | 12 | 8 | 1 | 7 | 20 | 8 | 4 |
| reads a variable at a computed month (window, anniversary, entry month) | 8 | 4 | 7 | 4 | 5 | 6 | 4 | 3 | 5 | 10 | 7 | 10 |
| t used in arithmetic (duration, calendar, modulo) | 2 | 2 | 2 | 3 | 2 | 5 | 2 | 2 | 2 | 3 | 2 | 2 |
| reads a variable at t+k (backward recursion) | 2 | 2 | 2 | 3 | 4 | 2 | 7 | 0 | 2 | 2 | 2 | 1 |
| recursion on an argument other than t | 1 | 0 | 0 | 1 | 2 | 3 | 0 | 0 | 0 | 1 | 2 | 0 |
| branch on t only | 1 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 0 | 2 | 1 | 0 |
| lag longer than one month (t-k, k>1) | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| sum over a range inside the formula | 1 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 | 0 |
