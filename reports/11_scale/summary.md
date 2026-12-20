# Scale study (11_scale)

Engine contract `2297cd1089444e680f7a6c5551ff1db74061e4428ee55d72f6829c5514a38592`. 1,260 timed calls on 60 farms of 128, 256, 512, 1024, 2048 panels, three service withdrawals per farm, one solver thread, 30 seconds per call. Failed nominal starts: 1. Issues found by the checks: 0.

## Two-flight limit

| panels | withdrawals | failed starts | REFLY answered in 2 s | REFLY answered in 30 s | REFLY median s | REFLY max s | REFLY plans | REFLY refusals, more than two flights | REFLY refusals, no legal pair | Row scan answered in 2 s | Row scan answered in 30 s | Row scan median s | Row scan max s | MILP answered in 2 s | MILP answered in 30 s | MILP median s | MILP max s |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 128 | 36 | 0 | 36 | 36 | 0.13 | 0.40 | 25 | 11 | 0 | 36 | 36 | 0.15 | 0.41 | 26 | 36 | 1.22 | 11.68 |
| 256 | 36 | 3 | 33 | 33 | 0.37 | 1.09 | 15 | 18 | 0 | 33 | 33 | 0.40 | 0.87 | 10 | 33 | 3.16 | 19.92 |
| 512 | 36 | 0 | 31 | 36 | 0.94 | 4.15 | 10 | 26 | 0 | 30 | 36 | 1.15 | 6.73 | 8 | 34 | 7.20 | 30 |
| 1024 | 36 | 0 | 1 | 36 | 3.11 | 5.01 | 2 | 34 | 0 | 1 | 36 | 3.37 | 6.58 | 0 | 32 | 11.96 | 30 |
| 2048 | 36 | 0 | 1 | 35 | 12.22 | 30 | 1 | 34 | 0 | 0 | 35 | 15.13 | 30 | 0 | 20 | 26.37 | 30 |

## No flight limit

| panels | withdrawals | failed starts | REFLY flight minimum in 2 s | REFLY flight minimum in 30 s | REFLY proved in 2 s | REFLY proved in 30 s | REFLY price open | REFLY refusals, no legal pair | REFLY median s | REFLY max s | REFLY median s to the flight minimum | mean flights needed | min flights needed | max flights needed | within two flights | flights needed per 100 panels | reassign-and-refly with a count | reassign-and-refly no legal pair | reassign-and-refly mean flights | shared | flights saved | mean flights saved | greedy plans | greedy without a plan in 30 s | greedy more flights | greedy extra flights | MILP proved in 30 s | MILP plan in 30 s | MILP plans above the minimum | MILP mean extra flights |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 128 | 36 | 0 | 36 | 36 | 35 | 36 | 0 | 0 | 0.18 | 2.23 | 0.13 | 1.72 | 0 | 5 | 25 | 1.35 | 36 | 0 | 5.64 | 36 | 141 | 3.92 | 36 | 0 | 7 | 11 | 33 | 33 | 0 | 0 |
| 256 | 36 | 3 | 33 | 33 | 29 | 33 | 0 | 0 | 0.39 | 21.37 | 0.30 | 3.64 | 0 | 10 | 15 | 1.42 | 33 | 0 | 10.88 | 33 | 239 | 7.24 | 33 | 0 | 10 | 17 | 22 | 22 | 0 | 0 |
| 512 | 36 | 0 | 34 | 36 | 26 | 35 | 1 | 0 | 0.64 | 30 | 0.44 | 6.44 | 0 | 20 | 10 | 1.26 | 35 | 1 | 19.94 | 35 | 467 | 13.34 | 36 | 0 | 14 | 37 | 18 | 18 | 0 | 0 |
| 1024 | 36 | 0 | 26 | 36 | 15 | 36 | 0 | 0 | 2.41 | 29.05 | 0.95 | 14.56 | 1 | 41 | 2 | 1.42 | 35 | 1 | 41.57 | 35 | 952 | 27.20 | 33 | 3 | 16 | 28 | 8 | 8 | 0 | 0 |
| 2048 | 36 | 0 | 14 | 36 | 4 | 27 | 9 | 0 | 6.75 | 30 | 2.55 | 27.11 | 1 | 78 | 2 | 1.32 | 34 | 2 | 79.97 | 34 | 1818 | 53.47 | 19 | 17 | 11 | 30 | 5 | 5 | 0 | 0 |

## Main numbers

At 2048 panels REFLY answered 1 of 36 started withdrawals within two seconds under the two-flight limit, with 1 plans and 34 refusals needing more than two flights. Without the limit it proved the flight minimum for 36 and the price as well for 27 within 30 seconds (median 6.75 s to both), and the minimum averaged 27.1 flights. On the 34 withdrawals that reassign-and-refly could also serve, REFLY needed 1818 fewer flights (53.5 per withdrawal). The MILP without a limit proved 5 of the 36.

