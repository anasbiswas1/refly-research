# REFLY | Execution stress protocol

This simulation follows the [frozen sample](freeze_04.md) and [execution plan](plan_v3.md). Notebook 07 adds operational details for the stress tests. The prior two-second estimates and decision criteria remain unchanged. This file and the run manifest are written before the first stress scene is generated.

## Question and sample

After one processing service is revoked, how often does a policy restore valid coverage when jobs can fail? How many new flights and how much incremental cost does it spend? Use 48 distinct synthetic farms from `refly3-stress`, six per original stratum. Use the frozen scene and nominal planning code. Rebuild visibility from panel corners. Restore the same initial paid state for each of three service withdrawals, three outcome streams, four scenarios and four policies. This gives 432 paired cases per scenario and 6,912 policy episodes altogether. Keep a failed nominal start as an incomplete episode and never replace a farm.

- **a** uses retained historic images, trusted raw frames from the paid mission and eligible new work.
- **b** disables historic reprocessing. **c** disables all reprocessing of frames from before the withdrawal. Both keep surviving products and may process frames acquired during recovery.
- **d** is trip-aware greedy with the same replay rights as a.

Policy rights always refer to the original paid mission. All four share the same execution and accounting rules. The two-dispatch limit includes failed flights. Jobs and routes are one-use. Each action costs its full price even when it fails or its product is later revoked.

## Decisions and receipts

Build a plan for the current trusted state and remaining budget. Policies a, b and c minimise remaining flights exactly using the zero, one and two flight tests. A second test over raw pairs checks each minimum and definitive refusal. The controller prices eligible minimum-flight routes with the first bounded search pass from notebook 03b (32 search nodes shared by the unresolved components of each route). Keep the cost bound and label any price still open. Policy d uses the original single-start greedy heuristic. A greedy dead end is a heuristic refusal.

The stress study tests decisions under failures. It uses deterministic work bounds so identical public states can share a checked planning answer within one farm. It does not measure two-second performance. There is no claim of globally optimal stochastic control or guaranteed minimum price.

Dispatch one ready action. Prefer available processing, then lower price, then smaller job ID. A child needs its successful flight receipt. Check identity, version, camera, parent, service and price. A failed processing job leaves its raw image intact and blocks only that job. A failed flight supplies no frames and also blocks all children. Check the current registry and panel coverage after every receipt and before completion. Retain a proposed suffix after success while the registry stays unchanged. On a failure or new revocation, discard the suffix and plan again. No policy knows future outcomes. The finite job catalogue bounds the number of attempts. Stop on verified completion, a documented refusal or budget exhaustion.

For each case, replay all receipts separately from the paid state. Reconstruct permitted work, parents, charges, coverage, remaining budget and the stop reason. A mismatch stops the run. A selected plan is never evidence of execution.

## Four scenarios

1. **Independent failures.** Flight success is 0.85 and processing success is 0.90. For each farm, key the draw to its outcomes seed, withdrawn service, stream number, job ID and attempt number. Every job has at most one attempt. The key excludes the method and dispatch order.
2. **Shared service outage.** A single hidden success draw per surviving service and episode replaces the individual processing draws. All calls to that service succeed together or fail together, with the same 0.90 marginal success probability. Old products stay trusted unless revoked. Flights keep their independent draws.
3. **Occluder.** A known opaque vertical screen spanning the farm along the local x = 0 aisle rises four simulation units above ground. Exclude a new view of a panel when a segment from the camera to any panel corner crosses the screen at height 0 through 4 inclusive. Historic and nominal images are unchanged. Use independent action draws.
4. **Second registry change.** Immediately after accepting the first attempted job's receipt, even on failure, withdraw one uniformly chosen surviving service before the completion check. Invalidate all of its products including free historic evidence. Record the updated version. A policy that stops before attempting any job never reaches this event. Report exposure separately. Use independent action draws.

These are declared simulation conditions. The shared outage, screen and second revocation are separate changes to the independent scenario. Pair identical action draws where the condition permits. Version checks assume a trusted registry and action records. No physical flight, field calibration or compromise detection is modelled.

## Reporting

Report verified completions per scheduled episode, refusal categories, completion after failures, and attempted flight and processing costs including unsuccessful episodes. Show both, a-only, comparator-only and neither counts. Compute additional completions per 100 on the full denominator. Report comparator minus a for flight attempts and price among joint completions. Undefined differences stay missing. Low charges can reflect early refusal. Within each scenario use 10,000 paired draws of whole farms within each stratum, seed 72931, and recompute each ratio from the sampled totals. Count undefined draws. These descriptive intervals support no new confirmatory decision. Never pool scenarios or mix the sample with earlier experiments.
