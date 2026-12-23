# Real plant, REFLY on the PV Hawk maps (notebook 18)

- Panels: 1332 modules found in both maps (2377 in scan A, 2373 in scan B; median distance after joining 0.719 m); 0 more have no valid pair and are left out.
- Stored frames: 768 keyframes of scan A and 2361 of scan B.
- M1: 24917 of 25548 views counted by the rule have a real detection (97.5%); the rule counts 99.9% of the 24939 real detections.
- M2: processing only; 354 frames reprocessed, 0 new flights, price 708.0, planned in 64.736 s.
  - Exact optimum (MILP): limit, price None, new flights None.
  - Trip-aware greedy: found, price 710.0, new flights 0.
  - Reprocess every frame: valid, price 4394.0, new flights 0.
- M3: round 1 recovered 4701 of 4716 planned views; after 3 round(s) 1331 of 1332 panels are confirmed with 362 frames reprocessed (cost 724.0).
