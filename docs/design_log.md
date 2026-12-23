# Design log

Decisions taken after plan v2 (`docs/plan_v2.md`, 18 December 2026), each recorded before the notebook it affects is run.

## Amendment 0 (notebook 00): review of plan v2 against the development evidence

Checked facts.
1. The v2 prototype (`archive/REFLY_v2_Colab.ipynb`) runs; its one-farm recompute reproduces the stored farm 0
   records exactly; the reference solver chose different jobs at equal cost on three cases (ties).
2. The evidence in `reports/dev_v2/` matches plan v2: 56 withdrawals on 8 farms; 3 already valid, 8 processing only,
   13 one flight, 23 two flights, 8 more than two, 1 impossible. The binary reference model agrees on all 47 solvable
   flight counts and costs and on the 9 cases beyond two flights.
3. By source type. Service withdrawals (24): 10 need no flight, 7 one, 6 two, 1 more than two. Camera withdrawals
   (32): 1 needs no flight, 6 one, 17 two, 8 more than two or impossible. Reprocessing stored frames repairs service
   withdrawals; it cannot replace a camera viewpoint.
4. The go/no-go greedy priced image pairs, not trips. The trip-aware greedy beats it on all 16 band maps. On three
   100-panel maps with a proven optimum, the trip-aware greedy is 10 to 25 per 100 above the optimum and 1 to 11 per
   100 after the exchanges. Static planning is not the contribution.
5. The go/no-go compiler dropped (panel, loss) cases that no pair could serve (119 cases on 31 of 48 main maps),
   equally for every planner. Plan v2 keeps every requirement; that rule stands.

Decisions.
1. Primary result: new flights and cost saved against a reassign-and-refly recovery policy (new trips and their new
   frames only; no stored frame is processed again), from the same paid state. The exact 0/1/2-flight test proves the
   minimum and explains each refusal. Speed against the binary model and the row scan is a secondary result.
2. Main rival: trip-aware greedy repair with reprocessing allowed. Ablation: no reprocessing of historic survey
   frames (frames of the nominal mission may still be processed again).
3. Notebook 01 ports the prototype into `src/` with unchanged logic; its tests must reproduce
   `reports/dev_v2/development.json` and the exhaustive small checks (83 feasible and 45 infeasible at one flight,
   115 and 13 at two flights).
4. Notebook 02 runs the four policies on the 8 development farms. If the saving comes mainly from service
   withdrawals, the paper is built on service revocation. Plan v3 follows notebook 02 and has no calendar.

## Amendment 1 · Recovery after processing-service revocation

Notebook 01 reproduced eight farms and the exhaustive checks. Notebook 02 used 56 withdrawals on those same development farms. These records guide the design only.

With two flights allowed, REFLY solved 23 of 24 service withdrawals, compared with 20 without historic replay, 10 for refly and 21 for greedy. Over the 10 shared REFLY and refly successes, mean savings were 0.500 flights and 24.092 cost units. The 13 additional repairs are separate. Camera savings were 0.167 flights and 13.510 units on 18 shared successes. Service gains in feasible budgets appeared on 7 farms.

Focus on service revocation. Greedy missed two solvable service cases and took an extra flight once. Most of the refly contrast reflects access to replay. Keep greedy as the main rival, camera loss as a secondary comparison and timing as a secondary outcome. Allowing full-price repeat routes kept the flight comparison unchanged. The separate unlimited-dispatch sensitivity saved 38 flights on 23 shared service cases. Use new farms for the timing pilot. See plan_v3.md and timing_pilot.md.

## Timing pilot · 2026-12-19 UTC

<!-- timing-cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc -->

HOLD. Deadline in seconds — undetermined. Provisional farms — 192. Pilot namespace — refly3-time. Confirmation and stress namespaces remain reserved. No confirmation cases opened.

[Decision, proof rules and exclusions](03_timing/cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc.md) · [Order, streams and code digests](../reports/03_timing/cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc/manifest.json) · [Precision estimates](../reports/03_timing/cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc/precision.csv).

## Timing pilot 03b · 2026-12-19 UTC

<!-- timing-16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e -->

The earlier Colab pilot stopped on HOLD with 91 of 96 service proofs and 43 of 48 on the larger layout. Six old pricing cases were checked separately. The revised enumerators keep the least expensive eligible product per raw, extract mandatory jobs, remove implied requirements and solve independent job groups. The row scan shares these reductions. The raw-pair model and the greedy policies remain unchanged.

PROVISIONAL. Deadline in seconds — 2. Provisional farms — 144. Pilot namespace — refly3-time-r2. Confirmation and stress namespaces remain reserved. No confirmation cases opened.

[Decision, proof rules and exclusions](03b_timing/16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e.md) · [Order, streams and code digests](../reports/03b_timing/16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e/manifest.json) · [Precision estimates](../reports/03b_timing/16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e/precision.csv).

## Confirmation design · 2026-12-19T17:32:52+00:00

<!-- freeze-55f95d128ef75212435a1a6f54a7a4b42bca0f82d4ecaab537c21ffb9f6824f5 -->

The Colab retry at `72c6a4d` passed the earlier proof rules. The original HOLD remains in the record. The three gated methods each proved 96 of 96 service decisions at two seconds. The binary model proved 71 at that deadline. All 128 events agreed with both references by 30 seconds. These are pilot results.

Freeze 144 new farms, 2 seconds per method, 7,056 calls and the paired farm analysis. Rotate the seven methods across both farm and source. Keep confirmation in `refly3-test` and stress in `refly3-stress`. No held-out outcomes were used here.

[Protocol and exclusions](freeze_04.md) · [Order and source hashes](../reports/04_freeze/freeze.json) · [Analysis](../src/study_analysis.py)

Freeze ID `55f95d128ef75212435a1a6f54a7a4b42bca0f82d4ecaab537c21ffb9f6824f5`

## Confirmation results and table reconstruction

<!-- confirmation-tables-775865f924f72060e248c1636b0cf6e2ddc1891359fcdb932cbbbf805f34aac0 -->

The paired service study found 200 REFLY-only plans and 0 refly-only plans in 432 scheduled withdrawals. Both policies proved prices in 151 shared repairs. Total savings on these repairs were 110 flights and 6,046.24 cost units. Trip-aware greedy used more flights or missed a feasible repair on 51 of 351 REFLY successes.

[Tables and checks](../reports/06_confirmation/summary.md) · [Original measurements](../reports/05_confirmation/summary.md)

Keep fee sensitivity and any later price proof outside the two-second analysis. Check execution with a separate sample.

## Separate execution stress simulation

<!-- stress-12d8828c00d43c0e8e8c06754e3af819e4aaf61a52962ff6bda32a6ac6b19897 -->

The [execution protocol](execution_07.md) uses 48 separate synthetic farms. Across the four conditions it recorded 6,912 policy episodes and checked 37,737 receipts. The controller pays for all attempts. A plan counts as a completed repair only after verification of the executed work.

[Execution results](../reports/07_execution/summary.md) · [Manifest](../reports/07_execution/manifest.json) · [Paired estimates](../reports/07_execution/estimates.csv)

These results remain separate from the two-second planning experiment. The shared outage, screen and second revocation are modelling choices for this stress study.

## Comparing recovery after attempted work

<!-- execution-tables-0dcc6a64ca8bd34b1844f87f6d840eb68c72796c18232b0ff43d94caa0e755ad -->

[Tables and paired examples](../reports/08_execution/summary.md) reproduce the 48-farm simulation and add an exploratory breakdown by first action. Under independent failures, REFLY completed 46 more cases than greedy. In 43 of those net gains greedy declined before attempting work. In the second-withdrawal scenario the net difference after both acted was 25.

REFLY spent more per scheduled case than greedy in every condition. All four matched cost intervals against greedy include zero. After actual exposure to the second loss, reassign-and-refly completed no cases, so no shared savings estimate exists there. The execution study stays separate from the primary planning results.

## Sensitivity to the flight rules

<!-- sensitivity-9568b247784160a20100f505776fe4fbf2d5dba2dadc5635022fe92cbacb8bcf -->

[Supplementary planning results](../reports/09_sensitivity/summary.md) reuse the service cases from the planning study. With two flights, full-price repeats changed the reassign-and-refly feasible count from 151 to 152. On the original one-use catalogue without a cap, REFLY supported 432 cases against 431. It saved 1,089 flights across 431 common cases.

The two-flight limit matters for the number of feasible plans. Savings in flight count persisted when it was removed. The comparison changes access to replay. It does not identify an algorithmic gain over greedy. The original timed findings remain unchanged.

## Evidence for the manuscript

<!-- manuscript-evidence-6cbc33e51f2856143086997a8860c584c5089f86 -->

[Tables, figures and claims](manuscript_evidence.md) use the existing study releases. Keep the 151 paired savings cases separate from the 200 additional plans. Compare search quality against greedy with the same replay rights. Report the change under an unlimited budget and the higher execution charges alongside the completion gains. No new study cases were added.

## Scale study

<!-- scale-2297cd1089444e680f7a6c5551ff1db74061e4428ee55d72f6829c5514a38592 -->

[Scale results](../reports/11_scale/summary.md) use 60 new farms of 128 to 2048 panels in the `refly3-scale` namespace, three service withdrawals each and 30 seconds per call. At 2048 panels the two-flight limit refused 34 of 36 started withdrawals because more flights were needed. Without the limit REFLY proved 36 flight minima (mean 27.1 flights) and 27 prices and saved 1818 flights against reassign-and-refly on 34 shared withdrawals. The MILP without a limit proved 5.

## Refusal groups

<!-- groups-9be3161a0657a154db7428762cb39763c0b492a1da9bf4dbce106f609c640e3a -->

[Refusal-group results](../reports/13_refusal_groups/summary.md): a group of panels whose trip supports share no trip proves that at least that many new flights are needed, and its check rebuilds only those panels' pairs from raw frames. A confirmed group of three or more was found for 122 of 123 scale refusals and 334 of 416 planning refusals; the rest use the full check. Under the two-flight limit at 2048 panels, REFLY answered 12 withdrawals within two seconds (1 with the full check), median 3.05 s.

## Manuscript figures in the house style

<!-- figures-14 -->

[Figure record](../reports/14_house/figures.json): the seven manuscript figures were redrawn from the frozen planning design (04) and the committed releases (06, 09, 11 and 13) with numbered colour panels, simple icons, one colour per method and Arial lettering of 8 pt or more at 6.48 in. No number changed; each figure re-derives its numbers from the reports, and the drawing fails if two labels overlap.

## Manuscript figures, second pass

<!-- figures-15 -->

[Figure record](../reports/15_house/figures.json): after a review against the earlier figures, Figure 1 shows the paid products that are kept, the camera case and the algorithm numbers of the manuscript (1 option families, 2 flight test, 3 price search, 4 independent checks, 5 exact count and price, 6 refusal group, 7 acting on a plan); Figure 2A has its axis title again; Figure 5 shows the end values 432 and 431 and says that 431 is the count without a cap; Figure 6 has one key per panel and draws the counts without a limit as dashed lines; Figures 3 and 7 say "revoked" as the captions do. No number changed.

## Real plant, data and software

<!-- real-plant-16 -->

[Decision](../reports/16_real_plant/summary.md): no-go (PV Hawk's own tests did not all pass in the container). Two public thermal scans of the same twelve rows of a real solar plant (PV Hawk release v1.0.0) and PV Hawk's own image, run through udocker; projected detector time for both scans 1.1 h, limit 8 h.

## Real plant, the failing PV Hawk test

<!-- real-plant-16b -->

[Check](../reports/16b_real_plant_check/summary.md): the one PV Hawk test that failed in notebook 16 compares JPEG files byte for byte. With the rule written before this check (same frames, other outputs equal, every image at least 40 dB from the authors' copy), the amended decision is no-go (19 of 19 images are below 40 dB).

## Real plant, cause of the failing PV Hawk test

<!-- real-plant-16c -->

[Finding](../reports/16c_real_plant_cause/summary.md): with undistort=True, the setting before PV Hawk commit a92923e (26 January 2022), the images are the same as the authors' reference images of 20 January 2022. The no-go records of notebooks 16 and 16b are unchanged.

## Real plant, PV Hawk on both scans

<!-- real-plant-17 -->

[Results](../reports/17_real_plant_map/summary.md): PV Hawk ran unchanged on both public scans. Scan A: 2377 modules refined, 768 of 768 keyframes in the largest reconstruction. Scan B: 2373 modules, 2361 of 2361 keyframes. Gate for notebook 18: go.

<!-- real-plant-18 -->
## Notebook 18: REFLY on the real plant

Panels 1332; M1 precision 0.975, recall 0.999; plan processing only (354 frames, 0 flights, price 708.0); replay 1331 of 1332 panels confirmed in 3 round(s).

<!-- real-plant-19 -->
## Notebook 19: the real plant as a whole

Panels 2373 by line and position (notebook 18's rule: 337 of 1332 pairs the same module); thermal check decisive True at shift 0; REFLY 0 flights, 539 frames, price 1078.0; flying again: new flights at least 79 (count open; the best plan found needs 202); replay 2371 of 2373 panels confirmed in 3 round(s).
