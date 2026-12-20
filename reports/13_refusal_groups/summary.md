# Refusal groups (13_refusal_groups)

Engine contract `9be3161a0657a154db7428762cb39763c0b492a1da9bf4dbce106f609c640e3a`. Census of 1,185 withdrawals (1,008 planning, 177 scale) and 354 timed two-flight calls on the scale farms, 30 seconds per call. Issues found: 0.

## Census

| study | withdrawals | cases | refusals, more than two flights | with a confirmed group of three or more | full check needed | refusals, no legal pair | missing pair confirmed | median group on refusals | group equals the proved count | refusals with a proved count | group flights / proved flights | median ms to find and check | max ms to find and check |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| planning | service | 432 | 81 | 56 | 25 | 0 | 0 | 3 | 27 | 81 | 0.77 | 2.72 | 32.24 |
| planning | camera | 576 | 335 | 278 | 57 | 2 | 2 | 3 |  | 0 |  | 2.72 | 9.36 |
| scale | 128 panels | 36 | 11 | 11 | 0 | 0 | 0 | 3 | 6 | 11 | 0.85 | 3.90 | 27.45 |
| scale | 256 panels | 33 | 18 | 18 | 0 | 0 | 0 | 4 | 6 | 18 | 0.79 | 7.17 | 62.80 |
| scale | 512 panels | 36 | 26 | 25 | 1 | 0 | 0 | 6.50 | 14 | 26 | 0.86 | 21.85 | 110.00 |
| scale | 1024 panels | 36 | 34 | 34 | 0 | 0 | 0 | 9.50 | 10 | 34 | 0.81 | 64.41 | 395.58 |
| scale | 2048 panels | 36 | 34 | 34 | 0 | 0 | 0 | 20 | 5 | 34 | 0.83 | 158.11 | 857.43 |

## Timed calls under the two-flight limit

| panels | withdrawals | REFLY answered in 2 s | REFLY answered in 2 s before | REFLY answered in 30 s | REFLY answered in 30 s before | REFLY median s | REFLY median s before | REFLY max s | REFLY max s before | REFLY refusals checked by a group | REFLY refusals with the full check | REFLY refusals with a missing pair | Row scan answered in 2 s | Row scan answered in 2 s before | Row scan answered in 30 s | Row scan answered in 30 s before | Row scan median s | Row scan median s before | Row scan max s | Row scan max s before | Row scan refusals checked by a group | Row scan refusals with the full check | Row scan refusals with a missing pair |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 128 | 36 | 36 | 36 | 36 | 36 | 0.14 | 0.13 | 0.34 | 0.40 | 11 | 0 | 0 | 36 | 36 | 36 | 36 | 0.15 | 0.15 | 0.34 | 0.41 | 11 | 0 | 0 |
| 256 | 33 | 33 | 33 | 33 | 33 | 0.26 | 0.37 | 0.90 | 1.09 | 18 | 0 | 0 | 33 | 33 | 33 | 33 | 0.28 | 0.40 | 0.98 | 0.87 | 18 | 0 | 0 |
| 512 | 36 | 33 | 31 | 36 | 36 | 0.55 | 0.94 | 4.80 | 4.15 | 25 | 1 | 0 | 33 | 30 | 36 | 36 | 0.72 | 1.15 | 4.40 | 6.73 | 25 | 1 | 0 |
| 1024 | 36 | 26 | 1 | 36 | 36 | 1.37 | 3.11 | 3.09 | 5.01 | 34 | 0 | 0 | 22 | 1 | 36 | 36 | 1.84 | 3.37 | 3.82 | 6.58 | 34 | 0 | 0 |
| 2048 | 36 | 12 | 1 | 35 | 35 | 3.05 | 12.22 | 30 | 30 | 34 | 0 | 0 | 0 | 0 | 35 | 35 | 5.83 | 15.13 | 30 | 30 | 34 | 0 | 0 |

## Main numbers

A confirmed group of three or more panels was found for 122 of the 123 scale refusals and for 334 of the 416 planning refusals. On the scale refusals the groups add up to 0.824 of the proved flights. At 2048 panels REFLY now answered 12 of 36 withdrawals within two seconds (1 before), with a median of 3.05 s (12.22 s before).

Example figure: scale farm 24 (512 panels) after P2 loss, a group of 13 panels and a proved count of 13.

