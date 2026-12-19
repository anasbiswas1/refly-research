# REFLY v2 | Development evidence
18 December 2026. All maps and outcomes are synthetic. These are design and regression records. No physical drone was used. No held-out or field-performance claim follows.

## Start here

Open decisions.csv for one record per source withdrawal. Eight farms each contribute four camera and three processor withdrawals. Each withdrawal starts again from the same ordinary mission on that farm. The 56 cases share eight farms. They are dependent observations. A valid repair assumes that selected jobs succeed. Seeing a feasible plan is different from executing it.

- Already valid 3. Reprocessing alone 8. Exactly one extra flight 13. Exactly two 23. More than two 8. No catalogue solution 1.
- The direct binary model agreed on minimum flight count for all 47 feasible cases and excluded all nine remaining cases within the cap. It shares visibility inputs. Its status alone cannot distinguish a finite-catalogue obstruction from the two-flight limit.
- Two cases needed another processing search before a cost proof. Farm 1, P2 stayed at 102.67. Farm 7, P2 moved from 22 to 20. Both final costs matched the binary model. Keep the recorded first pass for fair comparisons.
- Job costs and all cost totals are integer hundredths. Divide by 100 for synthetic units. The dispatch setting itself is already in whole units. Percentages use a 0 to 100 scale. Missing cost is different from a zero charge. Follow-up fields are empty if no second pass was required.
- The notebook contains this snapshot and the scene generator. In REFLY_v2_Colab.ipynb select the default for summaries and small checks, or choose one farm or all farms to regenerate the corresponding records. Hardware and package versions can change timing. Reconstruct lists from development.json when analysing nested fields.

## Data files

1. legacy.csv holds 16 previously inspected static maps. The initial proposal uses trip-aware greedy. The final plan accepts only strict savings. Timings are descriptive.
2. paired.csv holds 8 calibration farms under four combinations of dispatch and route availability. Common input digests check pairing. Six cases cannot meet every requirement. Omitted counts describe impossible rows and forbid scoring a partial result as verified.
3. responses.csv records the nominal jobs, sunk cost, and replay or one-flight test per withdrawal. A conflict lists affected requirements and their eligible route sets. Job and route integers are local to a scene.
4. extension.csv records the 31 remaining catalogue-feasible cases after the one-flight test. route_check.csv compares candidate counts with a separate exact scan. Of 26,721 route pairs, 597 pass. No end-to-end timing advantage has been established.
5. milp.csv holds the original two-tier planner output and the separate mixed-integer solution. followup.csv contains the two expanded searches only. decisions.csv combines both passes by farm and source. All recovery costs exclude sunk costs.
6. development.json preserves the seven underlying tables with nested IDs and traces. recovery.png plots cumulative repair counts for the 56 withdrawals.
7. novelty_matrix.csv maps the 14 comparison records to their relevance. querylog.csv lists distinct queries recorded in the retrieved search results. The targeted search also used direct record lookups. It includes abstracts and preprint versions. It cannot establish priority, complete database coverage or peer-review status for every work.
8. manifest.json gives SHA-256 digests and the development runtime. The original experiment archive and the companion notebook are separate. The proposed full study also needs the versioned registry, run ledger, time-matched baselines and independent visibility checks specified in the plan.
