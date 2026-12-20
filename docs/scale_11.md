# REFLY | Scale study

Written before the run. It asks whether the planning results hold on larger farms. The planning study, its farms and its two-second results are unchanged.

## Farms and cases

- 60 new farms in the `refly3-scale` namespace: 128, 256, 512, 1,024 and 2,048 panels, laid out as 8×16, 16×16, 16×32, 32×32 and 32×64 panels. The 128-panel layout is the planning study's larger layout.
- Each size crosses retention (25% and 75% of survey frames kept) with balanced and concentrated service assignment, three farms per cell.
- Generator, cameras, services, trip catalogue (block and band trips), fees and pair rules are the planning study's. Each farm starts from its nominal paid mission, built as in notebook 05.
- Every farm has three service withdrawals (P0, P1, P2): 180 cases.

## Methods

Seven calls per case, in an order rotated across cases.

- **Two-flight limit**: REFLY, the row scan and the MILP, unchanged from the planning study.
- **No flight limit**: REFLY's two exact stages on its compiled panel requirements (fewest new trips, then the lowest bill at that count, as in notebook 09); reassign-and-refly with the same two stages; trip-aware greedy without a flight limit (one start); the MILP without a flight limit (raw-pair model with the flight weight in its objective).

## Timing

One killable worker per call, one solver thread and 30 seconds of wall time from the fork. The clock includes compiling the withdrawal. Results are read at 2 seconds (the planning deadline) and at 30 seconds. Scene generation and the nominal mission are outside the clock. A farm's records are reused after a restart only on the same CPU and library versions.

## Checks

- Every reported plan is rechecked from the raw records with independently rebuilt visibility, its policy exclusions and its bill.
- Exact methods agree on flights and price. Under the two-flight limit REFLY, the row scan and the MILP agree. Without a limit REFLY and the MILP agree when both finish.
- The uncapped REFLY minimum fixes the capped answer: at most two flights gives the same plan, more than two gives the refusal "more than two flights", and a missing legal pair gives the same refusal.
- No other plan uses fewer flights than the proved minimum.

## Outcomes per farm size

- Answers within 2 and 30 seconds, median and 90th-percentile time to a proved answer.
- Refusals by reason under the two-flight limit.
- The proved minimum number of flights without a limit (mean, range, per 100 panels).
- Reassign-and-refly flights and flights saved on cases both policies can serve.
- Trip-aware greedy cases that used more flights than the minimum.
- MILP proofs and the flights of its best plan.

These results are reported separately from the planning study.
