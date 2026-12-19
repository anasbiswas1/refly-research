# REFLY | Execution stress

Each scenario uses the same 48 synthetic farms. Each farm contributes 3 service withdrawals with 3 paired outcome streams each. Each policy pays for all attempted flights and processing jobs, including failures. These simulation results remain separate from the two-second planning study.

## Verified completions and charges

Charged cost is the mean across scheduled episodes. Early refusals can reduce spending. The no-failure count includes completions requiring no actions.

| Scenario | Method | Complete / scheduled | No failures | After failures | No actions needed | Mean charge |
|---|---|---|---|---|---|---|
| independent | REFLY | 351 / 432 | 156 | 195 | 15 | 60.12 |
| independent | Nominal replay | 229 / 432 | 119 | 110 | 15 | 50.22 |
| independent | Reassign and refly | 103 / 432 | 80 | 23 | 15 | 18.71 |
| independent | Trip-aware greedy | 305 / 432 | 142 | 163 | 15 | 45.00 |
| outage | REFLY | 354 / 432 | 302 | 52 | 15 | 60.24 |
| outage | Nominal replay | 235 / 432 | 200 | 35 | 15 | 50.87 |
| outage | Reassign and refly | 103 / 432 | 91 | 12 | 15 | 18.71 |
| outage | Trip-aware greedy | 307 / 432 | 258 | 49 | 15 | 45.67 |
| occluder | REFLY | 352 / 432 | 153 | 199 | 15 | 60.63 |
| occluder | Nominal replay | 229 / 432 | 119 | 110 | 15 | 50.02 |
| occluder | Reassign and refly | 99 / 432 | 77 | 22 | 15 | 18.60 |
| occluder | Trip-aware greedy | 310 / 432 | 140 | 170 | 15 | 46.80 |
| registry | REFLY | 163 / 432 | 64 | 99 | 15 | 59.05 |
| registry | Nominal replay | 59 / 432 | 37 | 22 | 15 | 22.76 |
| registry | Reassign and refly | 15 / 432 | 15 | 0 | 15 | 11.27 |
| registry | Trip-aware greedy | 131 / 432 | 44 | 87 | 15 | 40.26 |

## Paired comparisons

Extra completions per 100 are REFLY minus the comparator across all scheduled episodes. Savings are comparator minus REFLY among shared completions only. Negative values favour the comparator. Both flight attempts and costs include failed actions.

| Scenario | Comparator | Both | REFLY only | Other only | Neither | Extra per 100 | Flights saved | Cost saved |
|---|---|---|---|---|---|---|---|---|
| independent | Reassign and refly | 102 | 249 | 1 | 80 | 57.407 (52.315 to 62.500) | 0.657 (0.486 to 0.826) | 36.430 (27.565 to 45.312) |
| independent | Nominal replay | 225 | 126 | 4 | 77 | 28.241 (24.074 to 32.407) | 0.396 (0.292 to 0.502) | 22.149 (16.219 to 28.303) |
| independent | Trip-aware greedy | 302 | 49 | 3 | 78 | 10.648 (6.944 to 14.583) | 0.026 (0.003 to 0.056) | 0.666 (-0.320 to 1.714) |
| outage | Reassign and refly | 102 | 252 | 1 | 77 | 58.102 (52.772 to 63.426) | 0.657 (0.480 to 0.828) | 36.825 (27.484 to 46.054) |
| outage | Nominal replay | 230 | 124 | 5 | 73 | 27.546 (23.380 to 31.713) | 0.409 (0.304 to 0.518) | 22.882 (16.768 to 29.255) |
| outage | Trip-aware greedy | 305 | 49 | 2 | 76 | 10.880 (6.944 to 14.815) | 0.026 (0.000 to 0.056) | 0.919 (-0.112 to 1.961) |
| occluder | Reassign and refly | 98 | 254 | 1 | 79 | 58.565 (53.935 to 63.194) | 0.663 (0.485 to 0.837) | 38.006 (28.553 to 47.331) |
| occluder | Nominal replay | 226 | 126 | 3 | 77 | 28.472 (24.537 to 32.407) | 0.389 (0.283 to 0.500) | 22.274 (16.409 to 28.528) |
| occluder | Trip-aware greedy | 308 | 44 | 2 | 78 | 9.722 (6.481 to 13.426) | 0.026 (0.003 to 0.054) | 0.654 (-0.313 to 1.682) |
| registry | Reassign and refly | 15 | 148 | 0 | 269 | 34.259 (28.935 to 39.352) | 0.000 (0.000 to 0.000) | 0.000 (0.000 to 0.000) |
| registry | Nominal replay | 57 | 106 | 2 | 267 | 24.074 (19.907 to 28.241) | 0.298 (0.138 to 0.500) | 18.125 (8.336 to 31.171) |
| registry | Trip-aware greedy | 127 | 36 | 4 | 265 | 7.407 (4.630 to 10.185) | 0.008 (-0.026 to 0.045) | 1.297 (-0.260 to 2.997) |

Descriptive 95% intervals use 10,000 paired whole-farm bootstrap draws within strata. Every selected farm retains all sources, streams and methods. Each draw recomputes the ratio of totals. See estimates.csv for denominators, contributing farms and omitted zero-denominator draws.

## Registry exposure

Different stopping times can change whether a policy encounters the second registry event. The full scheduled comparison includes these differences. Counts by exposure are descriptive.

- REFLY encountered the change in 372 episodes.
- Nominal replay encountered the change in 258 episodes.
- Reassign and refly encountered the change in 102 episodes.
- Trip-aware greedy encountered the change in 321 episodes.

See method_counts.csv for unsuccessful spending, action failures and stop reasons. Costs ending in 100 are integer hundredths. A blank savings value has no matched denominator.

## Evidence and limits

Replayed 37,737 action receipts against the registry and checked the stopping state.
The run retained 0 invalid nominal starts. There were 135 planning decisions with a verified candidate and an unproved price. A proved minimum applies only to its current state and remaining flight budget.

Read the [simulation rules](../../docs/execution_07.md) for the assumptions. The per-scenario JSON lines contain the plans, checked receipts and final masks. The four scenarios use the same farms and may not be added as independent samples. These are simulated executions under declared probabilities. No physical aircraft or external service was used.
