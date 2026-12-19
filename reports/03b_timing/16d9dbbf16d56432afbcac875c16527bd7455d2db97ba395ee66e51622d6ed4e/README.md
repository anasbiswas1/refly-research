# REFLY timing pilot | Reading the results

Start with decision.md, then read precision.csv and contrasts.csv. These are pilot measurements from simulated farms. They are for planning and provide no evidence of physical drone operation. A verified result is a proposed repair under successful execution.

## Case and method identifiers

- The manifest lists 32 farms, 96 service events and 32 camera events. For every event, policies start from identical paid jobs. The original seven-method comparison contributes 896 slots. Another 96 reverse-order repeats measure timing noise on P0. Never count those repeats as new events.
- a permits both forms of replay. b disables historic replay. c keeps valid derivatives but allows new processing only on newly flown frames. d is the trip-aware greedy policy. multi explores up to three distinct first choices. binary is the independent raw-pair mixed-integer model. scan exhaustively checks trip sets using one bit per panel. The two references use a's action set.
- For the exact methods, eligible products and paid jobs are filtered after the timer starts. The binary model removes panels already backed by a paid pair. It still reconstructs the raw-pair geometry from the independently verified visibility data. Single- and two-flight enumeration share pricing with scan. A simple upper bound from a verified incumbent can survive a timeout.
- The second visibility implementation reconstructs the panel corners in common scene preparation. Final validation uses the verified visibility matrix, independent angles and the selected jobs. Flight count takes priority over incremental cost. All costs are synthetic. Fields ending in 100 are integer hundredths.

## Changes since 03

Only the enumerators a, b, c and scan use the new pricing reductions. The new seed namespace is independent of the previous pilot. See regression.csv for six old failures checked separately. Do not combine those rows with the fresh measurements.

## Files

| File | Contents |
|---|---|
| manifest.json, inputs.json | Code digests, seed streams, order, farm specifications, original paid state as a bit mask, input digests and environment. Job IDs follow the deterministic scene order. |
| traces.jsonl | One checked record per scheduled measurement. Includes solver statuses, reported bounds, job sets, conflicts when available and timestamps. The hash covers the record before the output_hash field was added. |
| runs.csv | Raw 30-second outcomes including repeats. elapsed measures wall time from the solver start, excluding process setup and storage. A hard timeout is charged the full limit. |
| candidate_events.csv, selected.csv | Deadline snapshots from trace prefixes. elapsed and timeout retain the full-run measurements. For each candidate use capped_s, censored, status, first_s, proof_s, flights and cost100. A later incumbent never substitutes for the one available by that deadline. |
| deadlines.csv | Proof rates over started service events. A valid negative proof counts as a decision. The greedy methods need no proof and have no gate. |
| timing.csv, repeats.csv | Per-layout timings at each candidate deadline, counts and reverse-order timing differences. Capped medians include censored observations. Proof times use only closed cases. |
| event_comparisons.csv, contrasts.csv | Event records and paired summaries at the chosen deadline, or at the ceiling if no deadline passed. Positive savings mean fewer flights or lower cost for a. Rival speed counts are restricted to joint successes or joint proofs, as labelled. |
| ceiling_comparisons.csv, ceiling_contrasts.csv | Same comparison at the complete 30-second ceiling. |
| unresolved.csv | Invalid starts, open or censored runs and heuristic refusals at the ceiling. Blank costs are undefined. A verified incumbent is distinct from a proof of optimality. |
| precision.csv | Farm-cluster bootstrap estimates, missing draws and unrounded study sizes. Missed or longer greedy plans include timed-out opportunities with no proposal for the operational precision endpoint. |
| decision.json, decision.md | Provisional choices, hold reasons, assumptions and scope. The timing pilot never launches confirmation. |
| checksums.json | SHA-256 for every other report file. |

open_reference_checks.csv compares open results from a, binary and scan against any closed like-for-like result at the same deadline. External agreement never changes the measured proof status.

The same notebook creates a separate report directory for each combination of code, analysis and measurements. A new CPU configuration can change the timing choices. Keep the version from the intended execution environment as the basis for the study.
