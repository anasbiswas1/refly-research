# Tables for the REFLY manuscript

All costs are synthetic. Savings use joint successes only. Parentheses show 95% intervals. The execution and sensitivity analyses are descriptive.

## T1 · Verified recovery plans after a service withdrawal

| Policy | 0 | 1 | 2 | Plans | Over two | Impossible | Declined | Timeout |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| REFLY | 133 | 133 | 85 | 351 | 81 | 0 | 0 | 0 |
| Nominal replay | 52 | 97 | 95 | 244 | 188 | 0 | 0 | 0 |
| Reassign-and-refly | 25 | 53 | 73 | 151 | 280 | 1 | 0 | 0 |
| Trip-aware greedy | 133 | 109 | 82 | 324 | 0 | 0 | 108 | 0 |
| Three-start greedy | 133 | 110 | 81 | 324 | 0 | 0 | 107 | 1 |

Each policy had two seconds on the same 432 events. Columns 0 to 2 count new flights. A greedy refusal is a heuristic decision. Timeout means no verified plan arrived. The 133 zero-flight REFLY plans include 25 already valid cases.

[method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/method_counts.csv)

## T2 · Savings on jointly verified service plans

| Measure | REFLY | Reassign-and-refly | Saved | Mean saved (95% interval) |
| --- | --- | --- | --- | --- |
| Flights | 89 | 199 | 110 | 0.728 (0.620 to 0.833) |
| Cost units | 4,648.11 | 10,694.35 | 6,046.24 | 40.04 (34.39 to 45.80) |

Both costs were proved on all 151 matched cases from 105 farms. Each total includes ties. Savings are the comparator minus REFLY. A case without two plans has no savings value. Costs use simulation units.

[paired totals](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/paired_totals.csv) · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/estimates.csv)

## T3 · Planning with identical replay permissions

| Comparator | Matched | More flights | Refused | Combined | Equal flights | Mean cost gap |
| --- | --- | --- | --- | --- | --- | --- |
| Trip-aware greedy | 324 | 24 | 27 | 51/351 | 300 | 0.352 |
| Three-start greedy | 324 | 23 | 27 | 50/351 | 301 | 0.330 |

Count a longer plan or a refusal only among 351 verified REFLY plans. The cost gap uses only equal-flight pairs. The three-start timeout fell outside these 351 cases.

[contrasts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/contrasts.csv)

## T4 · Changing one flight rule at a time

| Rule | REFLY | Baseline | Both | Mean flights saved | Mean cost saved |
| --- | --- | --- | --- | --- | --- |
| Original | 351 | 151 | 151 | 0.728 (0.620 to 0.833) | 40.04 (34.39 to 45.80) |
| Paid repeats | 351 | 152 | 152 | 0.737 (0.629 to 0.842) | 40.58 (34.88 to 46.35) |
| No flight cap | 432 | 431 | 431 | 2.527 (2.422 to 2.633) | 156.61 (151.04 to 162.23) |
| Lower fee | 351 | 151 | 151 | 0.728 (0.620 to 0.833) | 28.39 (24.23 to 32.65) |

The baseline is reassign-and-refly. Each row uses the same 432 service events. Each mean and its 95% interval uses the indicated shared cases. The unlimited condition keeps the one-use catalogue. The lower dispatch fee changes from 20 to 4 units.

[comparisons](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/comparisons.csv) · [intervals](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/intervals.csv)

## T5 · Verified simulated recoveries under a two-flight limit

| Condition | REFLY | Nominal | Reassign | Greedy | Gain vs greedy per 100 |
| --- | --- | --- | --- | --- | --- |
| Independent failures | 351 | 229 | 103 | 305 | 10.65 (6.94 to 14.58) |
| Shared outage | 354 | 235 | 103 | 307 | 10.88 (6.94 to 14.81) |
| Screen | 352 | 229 | 99 | 310 | 9.72 (6.48 to 13.43) |
| Second withdrawal | 163 | 59 | 15 | 131 | 7.41 (4.63 to 10.19) |

Each row uses 432 scheduled cases on the same 48 stress farms. Nominal allows only paid mission replay. Reassign requires fresh acquisition for new processing. The last column includes a descriptive 95% interval.

[method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/method_counts.csv) · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/estimates.csv)

## T6 · Charges on all cases and joint completions

| Condition | REFLY | Greedy | Reassign | Both with greedy | Cost saved vs greedy |
| --- | --- | --- | --- | --- | --- |
| Independent failures | 60.12 | 45.00 | 18.71 | 302 | 0.67 (-0.32 to 1.71) |
| Shared outage | 60.24 | 45.67 | 18.71 | 305 | 0.92 (-0.11 to 1.96) |
| Screen | 60.63 | 46.80 | 18.60 | 308 | 0.65 (-0.31 to 1.68) |
| Second withdrawal | 59.05 | 40.26 | 11.27 | 127 | 1.30 (-0.26 to 3.00) |

Mean charges cover all 432 scheduled cases including failed work. The last column uses greedy minus REFLY only when both recovered. Its descriptive 95% intervals all include zero.

[method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/method_counts.csv) · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/estimates.csv)

## S1 · Secondary comparison after a camera withdrawal

| Policy | Scheduled | No flight | One flight | Two flights | Plans | Over two | Impossible |
| --- | --- | --- | --- | --- | --- | --- | --- |
| REFLY | 576 | 7 | 70 | 162 | 239 | 335 | 2 |
| Nominal replay | 576 | 7 | 70 | 162 | 239 | 335 | 2 |
| Reassign-and-refly | 576 | 5 | 41 | 149 | 195 | 376 | 5 |

These 576 events came from the planning farms. The matched comparison with reassign-and-refly covers 195 cases. Keep camera withdrawals separate from the service analysis.

[method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/method_counts.csv)

## S2 · Planning times and proof status

| Loss | Method | Plans | Proofs | Censored | First | Proof | Capped | P90 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Service | REFLY | 351 | 431 | 1 | 47.06 | 55.97 | 56.53 | 155.00 |
| Service | Row scan | 351 | 431 | 1 | 48.34 | 58.86 | 59.18 | 155.24 |
| Service | Binary model | 286 | 350 | 82 | 253.04 | 354.00 | 552.10 | 2000.00 |
| Camera | REFLY | 239 | 576 | 0 | 21.83 | 44.84 | 45.12 | 94.11 |
| Camera | Row scan | 239 | 576 | 0 | 22.09 | 44.51 | 44.78 | 89.37 |
| Camera | Binary model | 239 | 576 | 0 | 194.18 | 221.97 | 222.04 | 417.77 |

Times are milliseconds. First and Proof are medians conditional on reaching each milestone. Proofs include certified refusals. Capped and P90 use all calls with the two-second cap. A verified plan can have an open price.

[timing](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/timing.csv)

## S3 · Exposure to the second withdrawal

| Policy | Exposed | Recovered after exposure | Unexposed | Recovered unexposed |
| --- | --- | --- | --- | --- |
| REFLY | 372 | 148 | 60 | 15 |
| Nominal replay | 258 | 44 | 174 | 15 |
| Reassign-and-refly | 102 | 0 | 330 | 15 |
| Trip-aware greedy | 321 | 116 | 111 | 15 |

Exposure follows the first attempted action and depends on the policy. All 15 shared recoveries with reassign-and-refly required no work. No joint savings estimate is available after actual exposure.

[registry exposure](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/registry_exposure.csv)

## S4 · Where the net gain over greedy arose

| Condition | Early refusal gains | Both started | REFLY only | Greedy only | Total net |
| --- | --- | --- | --- | --- | --- |
| Independent failures | 43 | 321 | 6 | 3 | 46 |
| Shared outage | 43 | 321 | 6 | 2 | 47 |
| Screen | 38 | 324 | 6 | 2 | 42 |
| Second withdrawal | 7 | 321 | 29 | 4 | 32 |

Exploratory breakdown. Early gains count REFLY completions after greedy declined before work. The two exclusive counts are restricted to pairs where both acted. Total net is early gains plus REFLY only minus greedy only.

[greedy stages](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/08_execution/greedy_stages.csv)

## S5 · Supported plans by access to images and flight allowance

| Maximum flights | Reassign | Nominal replay | REFLY | Nominal gain | Historic gain |
| --- | --- | --- | --- | --- | --- |
| 0 | 25 | 52 | 133 | 27 | 81 |
| 1 | 78 | 149 | 266 | 71 | 117 |
| 2 | 151 | 244 | 351 | 93 | 107 |

Count plans meeting each allowance out of 432 cases. Start from reassign-and-refly, add mission replay, then historic replay. The two gains use this order. Do not add the rows as independent cases.

[budgets](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/budgets.csv)
