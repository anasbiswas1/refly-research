# REFLY | Timing pilot design

**Status** · Proposed protocol for notebook 03. No pilot or confirmatory data have been collected. Its purpose is to measure resources, validate implementations and choose the sample size. The paper’s primary outcomes remain additional flights and incremental cost.

## 1. Generate new inputs

Use 32 independent synthetic farms. Form eight strata from the following factors and draw four farms per stratum.

| Factor | Values |
|---|---|
| Layout | 4 × 16 and 8 × 16 panels |
| Retained historic raw fraction | 0.25 and 0.75 |
| Service assignment | Equal probabilities or a randomly assigned lead with 0.8 share and the others at 0.1 |

Use only the new timing namespace in config. Keep the existing four camera origins and three services. Save an ordered manifest before solving. Derive separate seed values with the existing seed function from namespace, stratum, replicate and component name. Separate geometry, archives, retention, service choice, fee permutation, block trips, band trips, method order and outcome streams. Give each frame and trip an ID independent of enumeration order. Compare input hashes before every paired run.

Keep 2.2 m panel spacing, 6 m row spacing, 25° tilt, 0.2 m position jitter and up to 10° rotation. Sample one survey rectangle per camera covering 50–80% of the scene, a 12 m grid and 11–13 m altitude. Apply the same four-corner field of view, range and incidence checks as the port. Use a 60° field of view, maximum range 16 m and maximum incidence 65°. Use complete 2 × 4 blocks with three shots and two- or four-block bands with two shots per block. Check both layouts for partial bands. Keep dispatch fee 20 and fixed service prices 1, 2 and 4. Retain all nominal raw images through the recovery epoch.

The v2 port supports only the development layout for this comparison. Implement 128 panels and independent random streams in a new generator before creating pilot seeds. Recheck the old port without changing its outputs. Verify boundary angles, impossible panels, parent links and independent corner visibility on small fixtures first.

## 2. Matched execution

1. Build each nominal plan once with the ported trip-aware greedy method and no withdrawal. Validate it. Preserve invalid starts in the manifest as start failures for every method. Do not draw a replacement.
2. Use three withdrawals from separate copies of the paid state for each farm. This yields 96 planned service cases. On one preselected farm per stratum also run all four camera withdrawals, giving 32 secondary checks. Select replicate zero before producing results.
3. Compare a, b, c and d under the same rules as notebook 02. On the exact action set of a also run the direct binary reference and the independent row scan with identical pricing. Run one additional greedy variant that starts from each of the three best distinct first bundles, then completes and prunes greedily. Select a verified result by flights, cost and sorted job IDs. Charge the entire search time. Keep original d as the main named rival.
4. Execute one untimed, separate fixture to load libraries. Limit numerical and solver threads to one before importing them in the timed worker. Record CPU model, runtime, package versions, available memory, solver settings and thread count. Run one method at a time on a single CPU runtime. Rotate the seven methods by seeded balanced order. Record the actual order.
5. Start the timer immediately before loss-specific filtering. Include projection, compilation, solver construction, retries, proof generation and independent validation. Exclude only common paid-state generation and file persistence. Retain first-valid, minimum-flight, final-cost-proof and wall times separately. Do not compare cached answers with new computations.
6. A run terminates on a valid final result, a checked impossibility or a wall limit. Place the solver in an interruptible worker. Send incumbents and proofs back before interruption. If budget expires, preserve a verified incumbent separately from proof status. A timeout is never a structural refusal.

## 3. Timing and diagnostic checks

Use a 30-second pilot ceiling. Log monotone timestamped milestones and derive candidate deadline outcomes at 2, 5, 10, 20 and 30 seconds from those traces. A method exceeding a smaller deadline has no later proof at that deadline. The binary model minimises one plus the total available fee as the additional weight per trip, then incremental fees. Check primal feasibility, objective reconstruction, status and integrality tolerances. A direct row scan tests every allowed route pair independently of partner intersections.

For each method show attempts, invalid starts, proof rate, first-valid rate, timeouts, medians and 90th percentiles by layout. Report censored counts and capped times. For the two exact references compare event-level flight count and optimum wherever both proofs close. Report cheaper or faster rival solutions. On the first service event of each farm, repeat a, the raw-pair model and row scan in reverse order once to assess timing noise. Those repeats contribute no additional independent observations.

The nominal budget is 128 events × 7 methods plus 32 × 3 repeats, or 992 timed runs. At 30 seconds the timed ceiling is 8 hours 16 minutes. Eligibility checks, scene preparation, persistence and diagnostic repeats take additional time. Checkpoint one farm, event, method and repeat at a time. Use a digest of the code, seed manifest, measurement contract and runtime. Store records in the ignored data area. Reuse only complete records with matching metadata. Invalidate a partially measured block if the host changes, preserving the original record and restart reason.

## 4. Rules for choosing resources and precision

- **Correctness first.** Resolve any disagreement on feasibility or an optimum under the same action set before proceeding. Confirm refusals using a separate implementation. A false closure or omission blocks the next stage.
- **Deadline.** Choose the smallest candidate deadline that gives a verified minimum-flight and cost decision or checked refusal for at least 95% of started service cases for each of a, b and c, and at least 90% for each layout within each of those methods. Apply the chosen ceiling to all rivals. Report unsolved references. If none passes, improve the implementation and repeat the timing exercise on a separate namespace. Keep the failed measurements. Do not drop hard farms.
- **Precision.** Treat each farm as one cluster. Within each of 10,000 bootstrap draws, sample four whole farms with replacement in each pilot stratum. Carry all policies and withdrawals together. For each draw recalculate the matched mean flight difference, matched mean cost difference, extra completion rate and the frequency of missed or needlessly longer greedy plans among a-solvable cases. Use seed 72931. Record undefined draws. If more than 1% are undefined for a target, extend the pilot in blocks of eight new farms, one per stratum, before selecting the study size.
- **Provisional recruitment.** Target half-widths of 0.10 flight, 5 synthetic units, 0.05 completion probability and 0.05 greedy disadvantage probability. For each endpoint let s be the pilot bootstrap standard deviation of its estimate and m the number of pilot farms. Compute m times the square of 1.96 times s divided by its target. Take the largest value and 144, then round up to a multiple of eight. Recalculate feasibility against measured CPU usage. These are precision choices, not evidence of power or operational significance. Report uncertainty about the pilot estimate.
- **Freeze.** Before any test farm is opened, save a dated design log entry with the code hash, method ordering, deadline, sample size, proof rules, exclusions, seed namespaces and analysis script. Assess service advantages separately from camera performance. If the stronger greedy variant removes the advantage, keep it in the comparison. Develop improvements on new development seeds only.

## 5. Records for notebook 03

Save a manifest with all expected keys, an event-level timing table, proof and bound records, input and output checksums, unresolved cases, a candidate-deadline summary, precision estimates and a written freeze decision. Keep every version of the decision log. Keep the historical plan and evidence unchanged. Notebook 03 must stop after the pilot decision. A separate numbered notebook will generate the held-out study.
