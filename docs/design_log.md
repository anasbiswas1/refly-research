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
