| Feature of a formula | CI | IP | PA | Term | ULB | WOL | WP |
|---|---|---|---|---|---|---|---|
| Spaces (parameterised by) | 2 (Projection[point_id]) | 2 (Projection[point_id]) | 2 (Projection[point_id]) | 2 (Projection[point_id]) | 2 (Projection[point_id]) | 2 (Projection[point_id]) | 2 (Projection[point_id]) |
| Formulas (Cells) | 67 | 79 | 70 | 75 | 78 | 65 | 103 |
| References (non-formula names) | 31 | 28 | 17 | 31 | 21 | 28 | 30 |
| Formula code lines (no docstrings) | 174 | 176 | 212 | 188 | 155 | 161 | 299 |
| sig: t only | 31 | 37 | 22 | 33 | 44 | 32 | 56 |
| sig: no argument | 24 | 33 | 28 | 32 | 31 | 30 | 42 |
| min/max/abs/round/int on scalars | 14 | 20 | 25 | 22 | 28 | 14 | 39 |
| table or array lookup by computed index | 17 | 24 | 22 | 21 | 18 | 15 | 22 |
| branch on a computed value (Python if on another variable) | 18 | 7 | 20 | 19 | 9 | 19 | 27 |
| branch on an argument, parameter or local | 13 | 11 | 18 | 12 | 7 | 7 | 17 |
| raises an error on invalid data | 10 | 8 | 12 | 9 | 5 | 6 | 6 |
| loop or comprehension inside the formula | 6 | 12 | 7 | 6 | 7 | 5 | 13 |
| compares t with something other than 0 (entry month, horizon, anniversary) | 3 | 7 | 4 | 7 | 5 | 10 | 17 |
| and/or on values | 6 | 4 | 10 | 7 | 2 | 8 | 12 |
| pandas / numpy / math call | 5 | 7 | 5 | 6 | 5 | 5 | 6 |
| self-recursive | 3 | 6 | 5 | 5 | 4 | 6 | 8 |
| sig: t and another argument | 8 | 3 | 8 | 5 | 3 | 3 | 5 |
| reads another variable at t-1 | 1 | 5 | 0 | 4 | 4 | 4 | 10 |
| sig: arguments other than t | 4 | 6 | 12 | 5 | 0 | 0 | 0 |
| branch on t only | 2 | 5 | 2 | 3 | 5 | 6 | 2 |
| reads the shared Data space through a Reference | 3 | 6 | 2 | 4 | 3 | 3 | 3 |
| stage argument (timing/kind): several values of one variable within a month | 3 | 2 | 2 | 2 | 3 | 3 | 5 |
| returns a table (DataFrame/Series) | 2 | 2 | 2 | 2 | 2 | 2 | 2 |
| t used in arithmetic (duration, calendar, modulo) | 3 | 1 | 2 | 3 | 1 | 1 | 2 |
| sum over a range inside the formula | 1 | 6 | 1 | 2 | 1 | 1 | 1 |
| reads a variable at t+k (backward recursion) | 1 | 2 | 4 | 1 | 1 | 2 | 1 |
| reads a variable at a computed month (window, anniversary, entry month) | 2 | 0 | 2 | 2 | 0 | 0 | 0 |
| recursion on an argument other than t | 0 | 0 | 4 | 0 | 0 | 0 | 1 |
