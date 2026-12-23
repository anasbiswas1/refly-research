# Real plant, the whole plant (notebook 19)

- Matching: 2373 panels, the same line and position in both maps (2377 modules of camera A, 2373 of camera B, 24 lines of 99); 4 modules of camera A and 0 of camera B have no partner.
- Notebook 18's rule: of its 1332 pairs, 337 join the same module, 977 join a module with its neighbour and 18 are other mismatches.
- Spacing check: best shift 0 on 21 of 22 complete lines; mean correlation by shift {'-2': -0.079, '-1': 0.123, '+0': 0.317, '+1': 0.173, '+2': -0.062}.
- Thermal check: best shift 0 on 24 of 24 lines; mean correlation by shift {'-2': -0.053, '-1': 0.214, '+0': 0.763, '+1': 0.012, '+2': -0.119}; decisive: True. Gate: **go**, the thermal images agree with the matching by line and position.
- Stored frames: 768 of camera A and 2361 of camera B. Camera A positions carried into the map of camera B: distance left 0.196 m (median), 0.375 m (90th percentile). Views on which the engine and OpenCV disagree: 0. Candidate trips: 672.
- M1: 44409 of 45573 views counted by the rule have a real detection (97.5%); the rule counts 99.9% of the 44447 real detections.
- M2: REFLY needs 0 new flights (count proved in 14.678 s) and reprocesses 539 frames for 1078.0 (best found; lower bound 760.0); whole plan in 479.543 s.
  - Trip-aware greedy: found, new flights 0, frames 530, price 1060.0.
  - Reprocess every frame: valid, new flights 0, frames 3122, price 6244.0.
  - Flying again: count open, new flights at least 79 (count open; the best plan found needs 202), frames None, price None.
  - MILP: limit, flight count open, frames None, price None.
- M3: round 1 recovered 8452 of 8515 planned views; after 3 round(s) 2371 of 2373 panels are confirmed with 559 frames reprocessed (cost 1118.0).
- M4, 1.00 of the stored frames kept (1 draw(s)): REFLY 0.0 flights on average (0 to 0), greedy 0.0 (more than REFLY in 0 draw(s), 0 extra flights in all), flying again at least 79.
- M4, 0.75 of the stored frames kept (10 draw(s)): REFLY 0.7 flights on average (0 to 1), greedy 0.7 (more than REFLY in 0 draw(s), 0 extra flights in all), flying again at least 79.
- M4, 0.25 of the stored frames kept (10 draw(s)): REFLY 36.5 flights on average (33 to 39), greedy 45.0 (more than REFLY in 10 draw(s), 85 extra flights in all), flying again at least 79.
