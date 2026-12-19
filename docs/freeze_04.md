# REFLY | Confirmation protocol

Recorded 2026-12-19T17:32:52+00:00. Pilot commit `72c6a4d2b3566b4158028128de59d464a823f377`. The original timing pilot remains on HOLD. The [second pilot](../reports/03b_timing/16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e/decision.md) sets the resource limits. Neither pilot, the six earlier checks nor the eight development farms enter confirmation.

## Question and population

After a processing service loses trust, how much do retained images reduce the number and price of new flights and processing jobs needed to restore valid panel coverage? Every scene and price is synthetic. The endpoint is a verified plan under successful execution. A separate experiment studies execution failures.

Use 144 new farms with 18 per stratum. Cross 64 or 128 panels with retention 0.25 or 0.75 and balanced or concentrated service assignment. Keep the original 2 × 4 block and band catalogue, 20-unit dispatch fee, processing fees of 1, 2 and 4, inclusive angle limits of 20 and 75 degrees and the independent corner check. Require two different cameras on two distinct raw images per panel. Retain all nominal raw frames until the recovery decision. Preserve already valid products.

Each farm contributes all three service withdrawals and all four camera withdrawals. Reset the same nominal paid mission for each event. The primary population has 432 scheduled service events. The 576 camera events are secondary. Keep failed starts, ties, already valid cases, refusals and timeouts. Never replace a farm. Record coverage loss before repair with the surviving paid jobs and the actual withdrawn source. Report the coverage-losing subset as a descriptive comparison.

## Methods, order and timing

The order file contains identifiers and method positions only. A separate notebook will derive each farm stream with seed_of(namespace, stratum, replicate, stream). Use `refly3-test` for confirmation. Draw the base order once with the order key. Its stored value is scan, a, binary, multi, c, d, b. Rotate left by the farm number plus the source index, modulo seven. Use zero-based sources in this order — P0, P1, P2, A, B, C, D. This avoids assigning the same first method to one source across every farm. No timing repeats enter the main study.

- a permits eligible historic and nominal processing. b blocks historic replay. c permits new processing only on newly flown frames. Each uses the same exact flight test and reduced pricing search. Minimise new flights first, then total incremental cost in integer hundredths. Allow zero, one or two new one-use trips.
- d is the main trip-aware greedy rival with replay. Multi uses three first choices. The binary model reconstructs raw pairs independently. The row scan independently enumerates routes and shares pricing with a. Both references have the same action set as a.
- Use one isolated, single-threaded CPU worker at a time. Give every method 2 seconds from loss-specific filtering through independent validation. Exclude worker setup, common scene preparation and storage. Preserve the pilot solver settings, including its internal 30-second limit and zero relative gap. Enforce the shorter external limit. Count a proposal only when verified within the window. Save the job IDs, loss mask, blocked jobs, minimum-flight evidence, price bounds, gap, proof, timings and outcome. Record the input digest and runtime. Reuse only matching checked records. Preserve conflicting records for diagnosis.
- A timeout with a valid plan remains a verified plan with an open price unless a proof arrived. A timeout without a plan is unresolved. A negative result requires a checked obstruction. Keep structural impossibility separate from exceeding two flights. Any independent disagreement or invalid proof stops the affected claim. Never credit a later solver return to an earlier deadline.

## Locked analysis

The entry point is `study_analysis.analyse(records, order)`. Require one row per scheduled call and the saved order. Report jointly verified, a-only, comparator-only and neither counts plus failure modes on the full scheduled population. A failed start contributes neither. Count extra verified repairs per 100 as 100 times the difference of exclusive counts divided by scheduled events.

Primary savings are the mean of c minus a for flights and for the whole incremental price among jointly verified service plans. Include zero differences and adverse outcomes. A failure has no flight or cost value. Distinguish verified incumbent effects from the joint cost-proof subset. Report bounds and the number left open. An optimality statement applies only where both proofs closed. The a versus c effect reflects legal access to replay.

For d and multi, use cases where a supplied a verified plan. Show longer plans, explicit greedy refusals and deadlines without a plan separately. Report matched and equal-flight cost differences. Describe a versus b and b versus c through the number of budgets supported by the returned plan. Count three minus its flight count on a verified plan and zero otherwise solely for this budget measure. This decomposition uses all events. Show time to verification, time to proof and unresolved counts for the references separately.

Resample whole farms within each of eight strata with 10,000 draws and seed 72931. Carry every policy and withdrawal together. Recompute ratios of totals in every draw. Use equal weights across strata and linear percentiles at 2.5% and 97.5%. Report undefined draws and exclude them only from the percentile calculation. With a zero denominator or more than 1% undefined draws for either primary endpoint, withhold the joint claim. Require both one-sided 97.5% lower bounds strictly above zero for joint savings. Zero is a directional threshold. No minimum useful operational benefit is assumed. The pilot precision targets are design inputs. Payment and flight comparisons are exact integers. Solver integrality tolerance is 1e-06. CSV replay uses 1e-08 relative and absolute tolerance.

## Separation and release

The measured planning estimate is 23.2 minutes of timed work plus setup, checkpoints and analysis. Publish signed farm results, per-source and stratum summaries, uncertainty, ties, unresolved cases and adverse examples. Repeat-route c, uncapped dispatch and lower dispatch fees are separate sensitivity analyses. Keep the 48 execution stress farms in `refly3-stress`, six per stratum with three paired outcome streams per service. The initial simulation probabilities are 0.85 for a flight and 0.90 for processing. Never pool these with the primary data.

The [machine record](../reports/04_freeze/freeze.json) binds this protocol, the tested code and the [order](../reports/04_freeze/order.csv). After the freeze commit, the next notebook must verify those hashes before generating any test farm. A changed scientific choice requires an explicit amendment before use. If viewed results influenced that change, use fresh data.
