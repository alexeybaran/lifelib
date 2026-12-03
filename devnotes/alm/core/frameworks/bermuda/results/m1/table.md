| path | name | exact: required assets (trials) | rule: required assets (trials) |
|---|---|---|---|
| 2000 | a_base | 546,142.3128 (7) | 541,593.9432 (8) |
| 2001 | b_down | 540,635.2787 (8) | 476,653.2826 (9) |
| 2002 | c_up | 551,002.5066 (7) | 603,773.6959 (7) |
| 2003 | d_down_up | 533,528.7520 (9) | 443,589.0643 (9) |
| 2004 | e_up_down | **557,935.8023** (8) | **630,252.1143** (7) |
| 2005 | f_down_pos_twist | 545,420.2199 (7) | 505,629.4506 (10) |
| 2006 | g_down_neg_twist | 539,713.5957 (7) | 491,209.3553 (7) |
| 2007 | h_up_pos_twist | 552,419.4105 (7) | 588,680.9209 (6) |
| 2008 | i_up_neg_twist | 546,543.9029 (7) | 577,914.7699 (6) |

| inner | BEL | binding path | status | trials | wall, 4 workers (s) | s / trial | max worker RSS (MB) |
|---|---|---|---|---|---|---|---|
| exact | 557,935.8023 | 2004 | converged | 67 | 128.1 | 6.24 | 2,211 |
| rule | 630,252.1143 | 2004 | converged | 69 | 115.9 | 5.82 | 2,435 |

s / trial: the workers' summed path solve times over the trials (no loading, no idle time); wall: from the pool's start, loading and binding included.
