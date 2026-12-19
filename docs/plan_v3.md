# REFLY v3 | Recovering drone inspection coverage after a processing service loses trust

**Working title**  
*Reprocess or Refly? Minimum-Flight Recovery of Multi-Drone Inspections After Processing-Service Revocation*

**Research question**  
After a completed solar inspection loses an image-processing service, how many new flights and how much additional cost can a drone coordinator save by reusing trusted data, while still proving that every panel has valid coverage?

This is a method paper. The contribution is a recovery algorithm, a way to verify its decisions and a policy for choosing actions after revocation. A security authority identifies the withdrawn service. The coordinator must invalidate affected products, preserve eligible evidence and choose what to do next. Camera loss is a secondary comparison. All experiments use synthetic scenes and CPU computation. No aircraft, paid endpoint or human subjects are required.

## 1. What prompted the change

Notebook 01 reproduced the eight development farms and the small enumerations. Notebook 02 compared four policies on the same paid states. The figures here record design choices only. Exclude these farms from the timing pilot and all confirmatory analyses.

| Withdrawal | Cases | Proposed within two flights | Refly within two | Greedy within two | Both proposed and refly | Mean flights saved | Mean cost saved |
|---|---:|---:|---:|---:|---:|---:|---:|
| Service | 24 | 23 | 10 | 21 | 10 | 0.500 | 24.092 |
| Camera | 32 | 24 | 18 | 16 | 18 | 0.167 | 13.510 |

The two savings columns use only the matched cases. On services, the proposed method used 7 flights across those 10 cases versus 12 for refly. Four cases saved flights. Additional cost fell from 598.37 to 357.45 synthetic units. The 13 extra service cases that became feasible are counted separately. They do not contribute an invented cost or flight count.

Allowing full-price repeat trips on previously paid routes left the service flight comparison unchanged and reduced mean cost savings to 23.996. Removing the two-flight cap in a separate exact calculation yielded 38 fewer flights across 23 jointly feasible service events, or 1.652 per event. One service event remained impossible for refly under the original one-use catalogue. These two checks change different assumptions.

**The strongest challenge.** On the 23 service cases solvable within two flights, the replay-enabled greedy method missed two feasible repairs and used one extra flight once. It tied the flight count on 20. Among the 21 shared successes the proposed method saved just 0.048 flights and 0.573 cost units per case. The corresponding camera counts were eight missed repairs and one extra flight out of 24 solvable events. The larger advantage over refly primarily measures access to replay. A separate gain over greedy is needed for a claim about planning quality.

## 2. Contribution and prior work

The comparison records in [the source matrix](../reports/dev_v2/novelty_matrix.csv) and [the query log](../reports/dev_v2/querylog.csv) are the starting literature search. Check the full texts and forward citations before claiming priority.

- [GP-Lenza and colleagues](https://portalcientifico.upm.es/en/ipublic/item/10546628) reassign inspection targets after vehicle failure or unusable data. Policy c is a controlled refly analogue. It uses exact optimisation within the same catalogue. It does not reproduce the published auction system.
- [Wang and colleagues](https://arxiv.org/abs/2608.10502) describe dependency-guided rollback and selective replay in agents. Here a retained raw can restore processing eligibility while the physical identity of the viewpoint stays fixed.
- [Gonçalves and colleagues](https://link.springer.com/article/10.1007/s11590-011-0289-z) study pair covering. [Esposito and colleagues](https://doi.org/10.1109/TSMC.2023.3327432) study fault-tolerant geometric sensing. The proposed contribution concerns the remaining work after a paid mission, the zero-to-two flight decision, shared processing cost and evidence that explains a refusal.

Reassignment, set intersection, geometric pairing, selective replay and branch-and-bound each have precedents. Test whether combining source-specific withdrawal with flight minimisation and verifiable recovery provides a useful advance. A speed advantage alone is secondary.

## 3. Threat model and state

An independent registry revokes exactly one service after a nominal survey has been paid for. All its products become unusable, including products accepted earlier. No future job may call it. A retained raw survives if its camera and capture record remain trusted. In the camera comparison remove all captures from that camera, every descendant and future jobs requiring that camera.

The coordinator observes the registry version, original raw IDs, camera identities, poses, capture epoch, service jobs, paid receipts and catalogue of remaining trips. It trusts those records and the verifier. Workers may submit stale, duplicate or unsupported evidence. Reject an obsolete registry version and re-evaluate before dispatch or completion. Detecting compromise, forged trusted records, correlated camera identities and physical flight safety are out of scope.

A panel needs two distinct raw images from different cameras in the same scene epoch. Both must pass visibility checks. Viewing rays must differ by 20° to 75° inclusive. Two derivatives of one raw never count as two views. The nominal survey must cover every panel once under ordinary operation. It has no special prepayment against future withdrawals.

## 4. Recovery problem

Let K contain the surviving paid jobs, B the blocked jobs and T the available new trips. For each panel r compile the set Aᵣ of permissible supporting job bundles. Form one bundle by uniting both products’ prerequisites, removing K and rejecting any blocked job. A surviving bundle can be empty. A panel with no bundle makes the catalogue infeasible. Keep every obligation, including an impossible one.

Choose new trips F and new processing jobs Y. Each processing job needs either an existing valid raw or its selected parent trip. Shared jobs are charged once. The optimisation is lexicographic.

$$
\min_{F,Y}\ \left(|F|,\ \sum_{j\in F\cup Y} c_j\right)
\quad\text{subject to}\quad |F|\le 2,\qquad
\forall r\ \exists A\in\mathcal A_r\ \text{with}\ A\subseteq F\cup Y .
\tag{1}
$$

The dispatch cap is a study assumption. Costs are synthetic. Each new flight costs 20 plus 0.5 per metre of the closed 3D route and 1 per photograph. Assign service fees of 1, 2 and 4 per frame by a permutation fixed for the farm. Round each job to integer hundredths before summing. The initial payment stays in the ledger. Report only new cost when comparing repairs. Analyse a dispatch fee of 4 separately.

## 5. Algorithm and proof obligations

1. Filter jobs and products by the current registry. Check the surviving plan against all panel IDs. Return an empty addition if valid.
2. Project each remaining bundle onto its new trips. Keep the processing requirements alongside it. Because a pair contains two raw frames, each with at most one new parent trip, its projection contains at most two trips.
3. Let U be the panels without a replay-only option. If U is empty, price replay with all new flights disabled. Otherwise let Sᵣ contain each single trip that can discharge panel r. A single trip suffices exactly when the intersection is nonempty.

$$
S=\bigcap_{r\in U} S_r .
\tag{2}
$$

4. If S is empty, record an inclusion-minimal conflicting set of panels by deleting rows while the intersection remains empty. For each candidate first trip a, let Nᵣ(a) be its partners in two-trip bundles. Keep only later trip IDs to prevent double counting.

$$
D(a)=\{b\in T:b>a\}\ \cap\
\bigcap_{\{r\in U\,:\,a\notin S_r\}}\bigl(S_r\cup N_r(a)\bigr).
\tag{3}
$$

5. A nonempty D(a) gives candidate pairs. If none survives, distinguish a panel with no legal bundle from a complete catalogue that needs more than two trips. Check the latter by scanning the original rows in the other orientation. A one-flight conflict alone cannot support a two-flight refusal.
6. Price the minimum feasible tier only. Remove duplicates and dominated processing sets within each panel. Seed a solution by marginal cost per newly covered panel. Branch on constrained rows. Sum minimum remaining fees only across rows whose possible unpaid jobs are disjoint. This is a valid lower bound because those rows cannot share an unpaid job. Compare every potentially improving route.
7. Return a verified plan with separate flags for minimum flight count and minimum cost. At 32 search nodes per priced choice retain the incumbent. Revisit unresolved choices at 4,096 nodes. The development code can finish with an uncapped search. A timed run must record open bounds and timeouts.

**Why the flight test is exact.** Any repair must support each panel with no new trip, a single chosen trip or both. Equations (2) and (3) enumerate exactly those alternatives after excluding rows that need no flight. Conversely choose one compatible bundle per panel and take their union. All its prerequisites are legal and shared jobs can coexist. This argument needs a fixed scene, simultaneous job availability and no additional coupling constraints. Batteries, global cost limits and mutually exclusive jobs require a different feasibility test. With m trips, u unmet panels and word size w, dense partner intersections take at most order m × u × ceil(m/w) word operations after indexing, plus output. Processing search can remain exponential.

## 6. Baselines and the information each may use

| Policy | Replay historic survey | Replay paid nominal frames | New acquisitions | Selection |
|---|---|---|---|---|
| a · REFLY | Yes, if retained | Yes | Yes | Minimum flights, then minimum incremental cost |
| b · No historic replay | No | Yes | Yes | Same exact method |
| c · Reassign and refly | No | No | Yes | Same exact method |
| d · Trip-aware greedy | Yes, if retained | Yes | Yes | Estimated cost per newly covered panel, then prune |

Every policy retains valid products. A fresh processing job on a paid trip counts as nominal replay, including the first processing of an unused nominal frame. Only c blocks that option. Give all policies the same loss, catalogue, nominal plan, fees, retained raw identities and two-flight allowance. Reuse identical input hashes per event. In the main catalogue each trip is a distinct one-use job. Repeat the comparison with a new fully charged copy of each paid trip for c. Copy its pose and camera origin, assign new raw IDs and preserve the two-flight limit.

Greedy groups each fresh trip with eligible child jobs. It estimates processing with the two cheapest surviving options per image and prices replay jobs individually. Rank by estimated price per newly covered row, then cost and stable IDs. Prune only newly selected jobs at actual prices. A dead end is a heuristic refusal. An exact repair on that case establishes a missed opportunity.

## 7. Outcomes and decision criteria

For a source withdrawal e and method p, record whether it provided a verified repair I, the new flight count F and incremental cost C. Keep proofs, unresolved searches, timeouts, impossible panels and start failures separate. Define M as the events where both a and c produce verified repairs under the same two-flight window.

$$
\Delta_F=\frac{\sum_{e\in M}(F_{ce}-F_{ae})}{|M|},\qquad
\Delta_C=\frac{\sum_{e\in M}(C_{ce}-C_{ae})}{|M|}.
\tag{4}
$$

Report both denominators and costs in synthetic units. For a claim of optimal savings require proof on both sides or report the verified incumbent and bounds separately. If M is empty, the savings are undefined. A failure has no flight or cost value. Count both-solved, a-only, c-only and neither for the entire study population. Show extra feasible repairs per 100 withdrawals and the matched flight and cost savings together. Include already valid cases and separately show withdrawals that invalidated coverage.

**Primary comparison.** Savings versus c quantify the value of replay in the proposed policy. A has more legal actions, so its exact minimum flight count cannot be higher on a shared instance. The empirical questions are the magnitude, how often the result changes, and the price of choosing fewer flights. Report negative cost savings when they occur.

**Main rival.** Against d report the proportion of a-solvable cases where d uses more flights or fails to return a valid plan. Show the two counts separately. Compare prices on matched successes and on equal-flight cases. Run a simple strengthened greedy check with alternative first choices on fresh pilot maps before freezing the rival. If it closes the gap, keep the result and narrow the planning claim. Never use the a-versus-c gap to claim an optimisation advantage over d.

**Mechanism.** Compare a with b and b with c. Count the number of feasible budgets in {0,1,2} for each policy. On verified repairs this equals 3 minus flights. Otherwise assign zero feasible budgets for this descriptive measure only. Differences telescope on all cases. Savings conditional on different matched subsets need not add. Separate a completed calculation with no dispatch cap and report its coverage. Time to a verified result versus a raw-pair binary model and a direct row scan is secondary.

## 8. Fresh study and inference

Use [the timing pilot](timing_pilot.md) to freeze runtime and precision choices. The proposed confirmation set starts at 144 new farms, 18 per stratum across two sizes, two retention levels and two service assignment distributions. Each farm contributes three service withdrawals, each from an independent copy of one paid mission. The provisional primary denominator is 432. Four camera withdrawals per farm supply 576 secondary events. Use disjoint seed namespaces for development, timing, confirmation and stress. Never replace an inconvenient farm.

Treat the farm as the sampling unit. Resample farms within each stratum with 10,000 paired bootstrap draws and seed 72931. Keep every source and policy together. Recompute the numerator and matched denominator on each draw. For equal allocation use pooled ratios. For unequal allocation take the ratio of equally weighted stratum means of totals and denominators. Show percentile intervals, matched counts, per-farm plots, zero-denominator draws and the completion difference. Grouped comparisons of source type, service share and retention are descriptive.

Claim joint savings only if both predeclared lower bounds exceed zero. Use one-sided 97.5% lower bounds for the two primary effects and publish two-sided 95% intervals. Include operational effect sizes, the fraction unresolved and all adverse outcomes. Freeze any minimum useful effects and numerical tolerances before the test. If intervals are inconclusive, retain the estimates and investigate a new method on new development data.

## 9. Execution and independent verification

The current experiments calculate plans under successful jobs. A later execution simulator must recheck registry version and coverage after every receipt, choose one ready tool, charge attempted work, and stop only with a verified completion, documented refusal or explicit budget expiry. A failed processor leaves the raw intact and blocks the failed job. A failed trip consumes a dispatch and yields no frames. Never submit an unexecuted plan as evidence of completion.

Use 48 separate stress farms, six per stratum. For each service loss draw three paired outcome streams. Start with trip success 0.85 and processing success 0.90, declared simulation values. Test a correlated outage, an occluder and a second registry change separately. Use stable random keys per action and attempt to avoid giving a method advance knowledge. Test a stale receipt, a repeated raw, wrong camera, blocked service, missing parent, failed flight, angular boundaries and an impossible panel. Rebuild visibility from scene corners in the independent checker before confirmation. The current binary reference shares the visibility matrix.

## 10. Implementation and release

- **01 completed.** Flat modules, source settings, enumeration and reproducibility tests. The archive and v2 evidence remain unchanged.
- **02 completed on development data.** Four matched policies, one-use and repeated-route checks, separate uncapped sensitivity, case records, refusal evidence and summary tables. Read [the decision log](design_log.md) before changing the claims.
- **03 planned.** Implement independent scene streams and the timing pilot. Freeze the setup, stronger greedy variant, resource bounds and sample size in a dated configuration. No confirmatory farm may be inspected in that step.
- **Later stages.** Use separate numbered notebooks for confirmation, execution stress and table regeneration. Store scene IDs, seeds, versions, paid jobs, blocked masks, action receipts, proofs, solver gaps, outcomes and times. Validate unique keys against the manifest and use atomic, content-keyed checkpoints. Keep large data outside version control.

Prepare a recovery example, a paired flight and cost table with sample sizes, the greedy comparison, a mechanism plot, signed per-farm differences and a separate timing appendix. Include an adverse case and a tie. Any incorrect completion or definitive refusal stops the claim. Record the counterexample, repair the method and reserve fresh data if results influenced the change.
