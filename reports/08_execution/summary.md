# REFLY | Recovery after attempted work

The [execution protocol](../../docs/execution_07.md) uses 48 synthetic farms with three service losses and three paired streams per farm. Each scenario has 432 paired cases. The same farms recur across scenarios. Keep the two-second planning results separate.

## Full schedule and matched completions

Extra completions per 100 use the full schedule. Flights and costs saved are the alternative minus REFLY among joint completions only, including failures and no-action ties. Parentheses give descriptive 95% intervals from 10,000 paired whole-farm draws within strata. [Original denominators and undefined draws](../07_execution/estimates.csv).

| Scenario | Compared with | Both | REFLY only | Other only | Neither | Extra per 100 | Flights saved | Cost saved |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Independent | Reassign-and-refly | 102 | 249 | 1 | 80 | 57.41 (52.31 to 62.50) | 0.657 (0.486 to 0.826) | 36.43 (27.56 to 45.31) |
| Independent | Nominal replay | 225 | 126 | 4 | 77 | 28.24 (24.07 to 32.41) | 0.396 (0.292 to 0.502) | 22.15 (16.22 to 28.30) |
| Independent | Trip-aware greedy | 302 | 49 | 3 | 78 | 10.65 (6.94 to 14.58) | 0.026 (0.003 to 0.056) | 0.67 (-0.32 to 1.71) |
| Shared outage | Reassign-and-refly | 102 | 252 | 1 | 77 | 58.10 (52.77 to 63.43) | 0.657 (0.480 to 0.828) | 36.82 (27.48 to 46.05) |
| Shared outage | Nominal replay | 230 | 124 | 5 | 73 | 27.55 (23.38 to 31.71) | 0.409 (0.304 to 0.518) | 22.88 (16.77 to 29.26) |
| Shared outage | Trip-aware greedy | 305 | 49 | 2 | 76 | 10.88 (6.94 to 14.81) | 0.026 (0.000 to 0.056) | 0.92 (-0.11 to 1.96) |
| Screen | Reassign-and-refly | 98 | 254 | 1 | 79 | 58.56 (53.94 to 63.19) | 0.663 (0.485 to 0.837) | 38.01 (28.55 to 47.33) |
| Screen | Nominal replay | 226 | 126 | 3 | 77 | 28.47 (24.54 to 32.41) | 0.389 (0.283 to 0.500) | 22.27 (16.41 to 28.53) |
| Screen | Trip-aware greedy | 308 | 44 | 2 | 78 | 9.72 (6.48 to 13.43) | 0.026 (0.003 to 0.054) | 0.65 (-0.31 to 1.68) |
| Second withdrawal | Reassign-and-refly | 15 | 148 | 0 | 269 | 34.26 (28.94 to 39.35) | 0.000 (0.000 to 0.000) | 0.00 (0.00 to 0.00) |
| Second withdrawal | Nominal replay | 57 | 106 | 2 | 267 | 24.07 (19.91 to 28.24) | 0.298 (0.138 to 0.500) | 18.13 (8.34 to 31.17) |
| Second withdrawal | Trip-aware greedy | 127 | 36 | 4 | 265 | 7.41 (4.63 to 10.19) | 0.008 (-0.026 to 0.045) | 1.30 (-0.26 to 3.00) |

![Additional verified completions](../../figures/08_execution/completion_gain.png)

## All attempted work

Mean charge across all 432 scheduled cases per policy, in simulation units. A refusal before the first job costs zero. In each scenario REFLY completed more cases and spent more in total than each alternative. The matched cost intervals against greedy all include zero.

| Scenario | REFLY | Nominal replay | Reassign-and-refly | Trip-aware greedy |
|---|---:|---:|---:|---:|
| Independent | 60.12 | 50.22 | 18.71 | 45.00 |
| Shared outage | 60.24 | 50.87 | 18.71 | 45.67 |
| Screen | 60.63 | 50.02 | 18.60 | 46.80 |
| Second withdrawal | 59.05 | 22.76 | 11.27 | 40.26 |

## Second withdrawal

A second service was withdrawn immediately after the first attempted job. Exposure depended on the policy. The wide drop in completions limits the claim under repeated revocation.

| Policy | Exposed | Completed after exposure |
|---|---:|---:|
| REFLY | 372 | 148 |
| Nominal replay | 258 | 44 |
| Reassign-and-refly | 102 | 0 |
| Trip-aware greedy | 321 | 116 |

All 15 joint completions with reassign-and-refly needed no action. The zeros in that matched row refer to those ties. No shared completion remained after exposure, so savings after the second loss are undefined.

## Exploratory breakdown against greedy

![Net completions by stage](../../figures/08_execution/greedy_stages.png)

Both policies can replay the same frames. A positive net difference can arise when greedy declines before work or after both policies act. These groups depend on the decisions made. They do not identify a causal effect.

| Scenario | Net | Greedy refused before work and REFLY finished | Both acted | REFLY alone finished after both acted | Greedy alone finished after both acted |
|---|---:|---:|---:|---:|---:|
| Independent | 46 | 43 | 321 | 6 | 3 |
| Shared outage | 47 | 43 | 321 | 6 | 2 |
| Screen | 42 | 38 | 324 | 6 | 2 |
| Second withdrawal | 32 | 7 | 321 | 29 | 4 |

After the same first receipt and the same two withdrawals, 279 pairs included 26 REFLY-only and 1 greedy-only completions. Greedy stopped immediately after that receipt in 16 of the 26 REFLY-only cases.

## Selected traces

Choose the shortest pair by combined receipt count within each rule, then the smallest REFLY ID. The rules select one gain after the same first receipt and a second loss, one independent greedy win with a failed REFLY flight, and one independent tie on flights and cost after both acted.

| Episode | Eligible pairs | Stop | Flights | Charge | Missing panels at stop |
|---|---:|---|---:|---:|---:|
| 02_P2_0_registry_a | 26 | complete | 2 | 104.83 | 0 |
| 02_P2_0_registry_d | 26 | greedy_refusal | 0 | 1.00 | 34 |
| 42_P1_2_independent_a | 3 | over_budget | 2 | 112.28 | 2 |
| 42_P1_2_independent_d | 3 | complete | 2 | 112.39 | 0 |
| 07_P0_0_independent_a | 183 | complete | 0 | 1.00 | 0 |
| 07_P0_0_independent_d | 183 | complete | 0 | 1.00 | 0 |

[Receipts](example_steps.csv) · [Starting groups](start_groups.csv) · [All pairs](paired_cases.csv) · [Cost by completion outcome](cost_by_outcome.csv) · [Resource totals](resources.csv)

Columns ending in 100 record integer hundredths. Extra charges and attempts use REFLY minus the alternative on all cases. Savings reverse the sign. The affected subset excludes cases where coverage already held. A blank mean has no qualifying pairs.

The simulation recorded 135 candidate decisions with open prices. Flight minima apply only at the current state. The simulation does not establish an optimal policy under uncertain execution or a field performance guarantee.
