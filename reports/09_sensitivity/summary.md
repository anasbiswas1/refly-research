# REFLY | Sensitivity to flight rules

The [protocol](../../docs/sensitivity_09.md) changes one assumption at a time. All comparisons reuse the same 432 processing-service withdrawals on 144 synthetic farms. Counts concern plans, with no execution failures or new deadline measurements.

## Plans and paired savings

The original comparator is reassign-and-refly. Savings are the comparator minus REFLY. Both policies must have a verified plan. Parentheses show descriptive 95% intervals using 10,000 paired whole-farm draws within strata.

| Rule | REFLY | Comparator | Both | REFLY only | Other only | Neither | Mean flights saved | Mean cost saved |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Original | 351 | 151 | 151 | 200 | 0 | 81 | 0.728 (0.620 to 0.833) | 40.04 (34.39 to 45.80) |
| Repeat routes | 351 | 152 | 152 | 199 | 0 | 81 | 0.737 (0.629 to 0.842) | 40.58 (34.88 to 46.35) |
| No dispatch cap | 432 | 431 | 431 | 1 | 0 | 0 | 2.527 (2.422 to 2.633) | 156.61 (151.04 to 162.23) |
| Lower fee | 351 | 151 | 151 | 200 | 0 | 81 | 0.728 (0.620 to 0.833) | 28.39 (24.23 to 32.65) |

## Effect of the flight limit

Under the original two-flight limit, REFLY supplied 200 additional plans. With no cap, the difference fell to 1. Of the 431 shared uncapped cases, REFLY needed fewer flights in 357 and the same number in 74. It required 613 flights against 1,702, saving 1,089 flights and 67,499.46 cost units.

![Feasible plans as the flight limit changes](../../figures/09_sensitivity/flight_limits.png)

This descriptive curve thresholds the exact uncapped minimum on each original one-use catalogue. Every limit includes cases already valid. No budget was selected from this curve. For jointly feasible cases, summing the gap over integer budgets reproduces the total flight saving. A case feasible for only one policy is excluded from that identity.

Among the original matched cases, removing the cap leaves the optimum unchanged. Additional joint solutions change the mean. See [the uncapped results by original outcome](unlimited_subsets.csv).

## Repeating a paid route

Buying a fresh copy made 1 additional withdrawal feasible. On the original 151 shared cases, 7 comparator prices fell. Their aggregate reduction was 5.46 units. With a fixed set of cases, REFLY saved 0.728 flights and 40.01 units per case. The table above also includes newly feasible cases. Changes in the denominator affect the mean.

## Exceptions and scope

- Farm 52, P0. A paid route copy brought reassign-and-refly within the two-flight allowance.
- Farm 117, P1. At least one panel lacks a legal pair for reassign-and-refly even with no cap. It contributes no savings value.
- Farm 1, P2, Lower fee. REFLY cost 11.02 units more. The planned flight saving was 1.

The unrestricted comparison still uses a finite catalogue. The advantage over reassign-and-refly measures the value of replay. The same-rights greedy result belongs to [the original planning study](../05_confirmation/summary.md). The [later price proof](../06_confirmation/supplementary_binary.csv) for one REFLY plan stays outside the timed window.

The lower fee replaces 20 with 4 per new flight. All costs are simulated. Files use integer hundredths in columns ending in 100. Blank event savings mean that a joint plan is absent. Aggregate sums use only the matched events.

[Event pairs](pairs.csv) · [Changes on repeat routes](repeat_changes.csv) · [Affected cases](affected.csv) · [All budgets](budget.csv) · [Farm totals](farms.csv) · [Intervals](intervals.csv) · [Plan evidence](plans.jsonl)
