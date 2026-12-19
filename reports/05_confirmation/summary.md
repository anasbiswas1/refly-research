# REFLY | Paired recovery results

144 synthetic farms, 2 seconds per method. Each result describes a verified plan or its absence at the deadline. No flight was executed.

## REFLY versus reassign-and-refly

Signed differences are comparator minus REFLY for jointly verified plans. Prices use synthetic units. All scheduled events contribute to the completion difference.

### Service withdrawals

Of 432 scheduled events, 151 had plans from both policies, 200 from REFLY alone and 0 from reassign-and-refly alone. Neither returned a plan on 81, including 0 invalid starts. The net difference was 46.2963 verified repairs per 100 events.

Mean signed differences were 0.7285 flights and 40.0413 cost units. Both prices were proved on 151 matches. REFLY cost more on 0 matches and used more flights on 0.

### Camera withdrawals

Of 576 scheduled events, 195 had plans from both policies, 44 from REFLY alone and 0 from reassign-and-refly alone. Neither returned a plan on 337, including 0 invalid starts. The net difference was 7.6389 verified repairs per 100 events.

Mean signed differences were 0.1436 flights and 9.9644 cost units. Both prices were proved on 195 matches. REFLY cost more on 0 matches and used more flights on 0.

## Service estimates

Intervals use paired whole-farm resampling within strata. Completion and greedy disadvantage use proportions. Proved estimates cover jointly optimal plans only.

| Measure | Denominator | Estimate | 95% interval | Undefined draws |
|---|---:|---:|---:|---:|
| flights | 151 | 0.7285 | 0.6200 to 0.8333 | 0/10000 |
| cost | 151 | 40.0413 | 34.3891 to 45.7953 | 0/10000 |
| completion | 432 | 0.4630 | 0.4259 to 0.4977 | 0/10000 |
| greedy | 351 | 0.1453 | 0.1146 to 0.1777 | 0/10000 |
| proved_flights | 151 | 0.7285 | 0.6200 to 0.8333 | 0/10000 |
| proved_cost | 151 | 40.0413 | 34.3891 to 45.7953 | 0/10000 |

The joint savings rule passed for verified plans. Within the jointly proved subset alone, it passed. This rule requires both lower bounds above zero and at most 1% undefined draws per endpoint. The comparison with reassign-and-refly measures access to replay. The comparison with greedy addresses planning quality.

## Greedy rivals after service withdrawal

Trip-aware greedy used more flights on 24 of the 351 REFLY successes. It returned no plan on 27 of those successes, including 27 explicit greedy refusals and 0 deadline expiries. The mean signed cost difference was 1.8812 across 324 matches and 0.3515 on 300 equal-flight matches.

Three-start greedy used more flights on 23 of the 351 REFLY successes. It returned no plan on 27 of those successes, including 27 explicit greedy refusals and 0 deadline expiries. The mean signed cost difference was 1.7948 across 324 matches and 0.3299 on 301 equal-flight matches.

## Reading the tables

Use contrasts.csv for the full population and the nonempty subsets of valid starts, already valid withdrawals and coverage losses. Use method_counts.csv for outcomes by method. See refusals.csv for explicit refusals and unresolved.csv for start failures, unfinished searches and open prices. Right minus left gives signed savings and timing differences. Positive budget gains indicate more supported flight budgets on the left.

Timing medians for first plans and proofs condition on the recorded milestone. Capped times include censored starts. Use pairs.csv for paired outcomes, examples.csv for ties and adverse outcomes and open_prices.csv for open prices under exact methods. Values ending in 100 are integer hundredths. A blank cost or time is unavailable.

## Measurement record

Freeze `55f95d128ef75212435a1a6f54a7a4b42bca0f82d4ecaab537c21ffb9f6824f5`. 7,056 scheduled measurements across 1 session(s). There were 0 failed nominal starts and 85 hard timeouts. A timeout can retain a verified plan. See records.csv for the evidence at two seconds. The input file records paid and blocked masks in hexadecimal. Each line of traces.jsonl contains one timed call or a failed-start placeholder in the locked order. A binary dual bound includes the flight weight and is reported separately.
