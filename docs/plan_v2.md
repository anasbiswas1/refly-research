A research and implementation plan for autonomous recovery after an inspection camera or processing service loses trust

**Proposed paper** How Many Flights Does Recovery Require? Verified Repair of Multi-Drone Inspection Evidence After Source Revocation

**Researcher** Md Anas Biswas, University of Portsmouth

## The decision the paper will solve

A solar farm has already been inspected when the operator withdraws trust in a camera or an image-processing service. The coordinator must find out whether the surviving evidence is sufficient, whether stored images can be processed again, or whether the team needs one or two extra flights. If no permissible action set works, it must explain why.

**Recommendation.** Develop the recovery method. Use the flight-exchange algorithm as a secondary application. Use a deterministic planning agent with a trusted evidence register, a verifier and simulated tools. The entire study is designed for a Colab CPU runtime.

## What has changed since the first plan

| Decision             | Reason for the revision                                                                                                            |
|----------------------|------------------------------------------------------------------------------------------------------------------------------------|
| Count every panel    | The pilot omitted 119 requirements. A full-coverage claim now requires every requested panel and loss check to pass.               |
| Optimise recovery    | The new question starts from a paid mission. The agent preserves eligible records and minimises new flights, then additional cost. |
| Test stronger rivals | Use direct mixed-integer optimisation, a second exact route enumeration and a trip-aware heuristic under equal deadlines.          |
| Prove the limit      | Explain which requirements rule out one flight and check all eligible pairs of flights before reporting a two-flight limit.        |

## Where the project stands

A CPU prototype has been implemented. On eight development farms, a separate solver confirmed the flight decision in all 56 withdrawal scenarios. Two costs required a larger search to certify. Comparative speed, performance on unseen farms and publication priority remain open.

Guide Pilot, p. 2. Prior work, pp. 3–4. Security and method, pp. 5–9. Development results, pp. 10–11. Study design, pp. 12–14. Implementation and submission, pp. 15–18.

# 2 What to retain from the original pilot

The uploaded go/no-go notebook evaluated static protection before a possible future loss. Its saved verdict supported further testing of the variation catalogue. That is a development decision. It cannot establish the superiority of a new method.

| Catalogue | Maps | All rows possible | Rows omitted | Greedy excess | Saving vs greedy |
|-----------|------|-------------------|--------------|---------------|------------------|
| Block 50  | 12   | 8                 | 5            | 8.54%         | 7.51%            |
| Block 100 | 12   | 9                 | 18           | 10.47%        | 9.24%            |
| Block 200 | 12   | 0                 | 32           | 6.12%         | 5.69%            |
| Block 300 | 12   | 0                 | 64           | 6.76%         | 6.19%            |
| Band 50   | 8    | 8                 | 0            | 53.96%        | 33.02%           |
| Band 100  | 8    | 8                 | 0            | 30.27%        | 18.56%           |

Source Original REFLY archive, 64 run records and the corrected pilot tables. Costs for incomplete maps refer only to the remaining requirements. Band catalogues include block routes.

## Three corrections that change the interpretation

**Completeness.** The original compiler and checker both skipped impossible rows. Thirty-one of 48 block maps were affected. All 24 large maps required omissions. Retain every map. Separate structural impossibility from the inability to finish searching before a deadline.

**Denominators.** For each map let G denote greedy cost and A the cheapest archived plan, including greedy. Excess is (G − A) / A. Savings are (G − A) / G. Average the individual ratios. On 100-panel band maps only two optimal costs were proven. The correct winning-plan mean is 18.125 trips. The original table used 56.375 from a different plan column.

**Comparator.** A greedy planner that prices an entire trip with its frames defeated the old greedy solution on all 16 band maps. At 100 panels the archived winner lost four comparisons and won four. The mean archived cost was 13.46% higher using the trip-aware cost as denominator.

## Consequences for the study

Changing route options, fees, geography and solver time together made the old comparison ambiguous. Pair all common inputs in future tests. Keep the old 40-map pilot, reference cases and these farm results out of confirmation. Retire the rule that the gap must grow with farm size.

# 3 Novelty search in robotics and agent recovery

**Search date** 18 December 2026. The closest domain precedent already addresses photovoltaic inspection after failures. A credible contribution must specify how the agent changes its choices when past evidence is withdrawn.

<table>
<colgroup>
<col style="width: 32%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr class="header">
<th>Primary study or preprint</th>
<th>What already exists and what REFLY must distinguish</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><a href="https://portalcientifico.upm.es/en/ipublic/item/10546628"><u>GP-Lenza et al., 2026</u></a><br />
Photovoltaic inspection</td>
<td>Distributed auctions assign targets again after a platform failure or poor data. Compare against a policy that reacquires affected targets. Test whether the archive can avoid the visit entirely.</td>
</tr>
<tr class="even">
<td><a href="https://doi.org/10.1002/rob.22342"><u>Luna et al., 2024</u></a><br />
Multi-UAV replanning</td>
<td>The team monitors execution and replans during coverage missions. Replanning itself is established. Our loss event can invalidate results from several already completed flights.</td>
</tr>
<tr class="odd">
<td><a href="https://doi.org/10.1109/TSMC.2023.3327432"><u>Esposito et al., 2024</u></a><br />
Fault-tolerant sensing</td>
<td>The authors optimise triangulating sensor deployments with quality, coverage and fault tolerance. Surviving geometric pairs alone are insufficient as a novelty claim.</td>
</tr>
<tr class="even">
<td><a href="https://arxiv.org/abs/2301.08953"><u>Mallick et al., 2023</u></a><br />
UAV photogrammetry</td>
<td>Second-order coverage connects multiple observations to reconstruction. Here geometry determines whether a product pair is admissible after a particular source is removed.</td>
</tr>
<tr class="odd">
<td><a href="https://arxiv.org/abs/2103.02733"><u>Schlotfeldt et al., 2021</u></a><br />
Resilient acquisition</td>
<td>RAIN uses receding-horizon planning under attacks on a sensing team. Our target is the smallest permissible additional flight count after a diagnosed loss.</td>
</tr>
<tr class="even">
<td><a href="https://arxiv.org/abs/2512.02375"><u>Lou et al., 2025</u></a><br />
Photogrammetry preprint</td>
<td>Online mesh quality guides path refinement. Distinguish the need for another viewing direction from the need to process an existing image on a trusted service.</td>
</tr>
<tr class="odd">
<td><a href="https://www.sciencedirect.com/science/article/pii/S0921889026003076"><u>Chen et al., 2026</u></a><br />
Information collection</td>
<td>Path planning already accounts for energy and UAV failure scenarios. The proposed decision jointly tests surviving records and new acquisition at a bounded flight count.</td>
</tr>
</tbody>
</table>

## The comparison the paper needs

Use the same admissible pairs for every method. Give the execution baseline access to surviving images and a fresh-flight catalogue. Comparing only against mandatory reflight would reward the extra option itself. Include both an unrestricted comparator and a replay-disabled ablation.

The linked records are a targeted search. Dates on arXiv references denote the public version consulted. The comparison describes the claims identified in the available records.

# 4 Novelty search in optimisation and provenance

<table>
<colgroup>
<col style="width: 32%" />
<col style="width: 67%" />
</colgroup>
<thead>
<tr class="header">
<th>Relevant work</th>
<th>Boundary of the contribution</th>
</tr>
</thead>
<tbody>
<tr class="odd">
<td><a href="https://doi.org/10.1007/11590156_13"><u>Hassin and Segev, 2005</u></a><br />
Set cover with pairs</td>
<td>A minimum-cost object set can already cover targets through pairs. Here a compatible image pair requires jobs and may share an acquisition cost with other pairs.</td>
</tr>
<tr class="even">
<td><a href="https://link.springer.com/article/10.1007/s11590-011-0289-z"><u>Gonçalves et al., 2012</u></a><br />
Exact and heuristic pair cover</td>
<td>An extended formulation and iterated local search already exist. Include a pair-cover solver and matched local search. Do not claim originality for combining greedy selection and exchanges.</td>
</tr>
<tr class="odd">
<td><a href="https://www.sciencedirect.com/science/article/pii/S0377221704008264"><u>Yagiura et al., 2006</u></a><br />
Three-flip search</td>
<td>Small exchanges are standard for set cover. Dropping two proposed flights and adding one is a secondary application of the repair computation.</td>
</tr>
<tr class="even">
<td><a href="https://www.csl.sri.com/users/gehani/papers/HICSS-2013.Re-execution.pdf"><u>Lakhani et al., 2013</u></a><br />
Optimised recomputation</td>
<td>Workflow provenance supports selective re-execution. Camera withdrawal additionally removes physical evidence that processing cannot restore.</td>
</tr>
<tr class="odd">
<td><a href="https://arxiv.org/abs/2608.10502"><u>Wang et al., 2026</u></a><br />
Agent repair preprint</td>
<td>Dependency-guided rollback preserves independently supported work and selectively replays computations. REFLY also prices new physical observations and shared processing.</td>
</tr>
<tr class="even">
<td><a href="https://arxiv.org/abs/2605.23311"><u>Yang et al., 2026</u></a><br />
DART preprint</td>
<td>Committed downstream effects constrain agent recovery. Completed flights remain paid. Only future actions may be cancelled or exchanged.</td>
</tr>
<tr class="odd">
<td><a href="https://link.springer.com/article/10.1007/s10462-022-10149-w"><u>Rodler, 2022</u></a><br />
Minimal explanations</td>
<td>Minimal conflict explanations are established. Test the value of showing the specific panel requirements that rule out each remaining route.</td>
</tr>
</tbody>
</table>

## Candidate contribution and limits of the search

The targeted search found no direct match for the entire decision procedure on pp. 6–9. The candidate advance is the exact classification of zero-, one- and two-flight repairs after historical source withdrawal, coupled with shared processing costs and checkable reasons for refusal. The individual set operations are standard.

Searches covered public scholarly and publisher records, arXiv, university repositories and web-indexed proceedings. Some comparisons use abstracts. Before claiming priority, repeat the search through the university library, follow citations in both directions and retain a dated screening log. The accompanying evidence package contains the starting queries and source matrix.

# 5 Security model and autonomous decisions

**Scope.** The coordinator operates on an inspection completed within one static scene epoch. A trusted authority withdraws one camera or one service after the nominal mission. Treat withdrawal as an input. Detecting the compromise is outside this paper.

| Event                     | What is removed                                                                                  | What the agent may reuse                                                                                                            |
|---------------------------|--------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------|
| Camera A withdrawn        | All historic and new observations from A, every derived product and future routes assigned to A. | Unaffected evidence from other cameras, even when it passed through the same trusted service.                                       |
| Service P0 withdrawn      | Every P0 product across cameras and new processing on P0.                                        | Original frames in the isolated archive, if their camera remains trusted. Other valid derivatives keep their original identity.     |
| Tool attempt fails        | The failed output option and any action whose prerequisite is unavailable.                       | A failed processing job leaves the raw frame intact. A failed flight consumes a dispatch and produces no frames in the basic model. |
| Agent submits stale proof | The completion proposal based on an earlier registry or mission version.                         | After a fresh check, still-valid receipts may support a new proof. No agent can authorise its own unsupported closure.              |

## Trust boundary

Trust the source registry, retained raw data, camera poses, capture epoch, service identity and successful tool receipts. Workers may propose incorrect or duplicate evidence. A separate verifier reconstructs the dependency chain and decides whether a proposed action or final certificate is admissible. Shared controllers and forged trusted metadata require a different model.

## Why this is an agentic security method

The planner maintains a goal, observes a withdrawal, revises its evidence, selects tools, pays for each attempt and checks the result before deciding again. A deterministic agent suffices. Its verifiable task is to recover source-valid geometric coverage. This provides no assurance that the image contains a true defect or that a real flight is safe.

**Two distinct experiments.** For recovery, evaluate the one identified withdrawal. For preparedness, require an ordinary check and all seven possible single-source losses on a common plan. An already protected mission would make a single known loss trivial, so the recovery experiment starts from an ordinary mission.

# 6 Model the remaining work

For each panel, form candidate observations from visible frames. A usable pair requires different raw IDs, different camera origins, the same scene epoch and viewing-ray separation between 20° and 75° inclusive. Retain every admissible processor option with its original raw identity.

| Symbol | Meaning                                                                                                                                                |
|--------|--------------------------------------------------------------------------------------------------------------------------------------------------------|
| r      | One required panel and loss scenario. The required list is fixed before filtering evidence.                                                            |
| K, B   | Retained successful jobs and blocked jobs. They are disjoint. Retained jobs incur no new cost. Blocking a trip also blocks its children.               |
| T, P   | Unexecuted admissible trips and unpaid processing jobs. Each new frame has one parent trip. Archive replay has no new parent trip.                     |
| Aᵣ     | Alternative job bundles for row r. Each is the union of both products’ prerequisites after removing paid work. Discard bundles touching a blocked job. |
| F, Y   | New trips and new processing jobs. Selecting a processing job requires its raw frame to exist or its parent trip to be selected.                       |

An empty bundle means that the row is already satisfied. An empty list of alternatives means no available job combination can cover it. Record the specific row and return catalogue infeasibility. The optimisation may never delete that requirement.

## Objective for recovery after a known withdrawal

Minimise the number of new flights first. Among solutions with that count, minimise additional cost. A flight provides several frames. Any shared job is paid once. The proposed recovery window allows at most two dispatches. Report a separate result when the window is insufficient.

$\forall\ r,\ \ \ \exists\ A\  \in \ A_{r}\ \ \  : \ \ \ A\  \subseteq \ F\  \cup \ Y,\ \ \ \ \ \ \ |F|\  \leq \ 2$

$C(F,Y{)\  = \ \sum}_{j \in F \cup Y}\ c(j)$

**Cost scale.** A trip costs a dispatch fee of 4 or 20, plus 0.5 per metre of the closed 3D route and 1 per photograph. Randomly assign processing fees of 1, 2 and 4 per raw frame to the three services once per farm. Round each job to integer hundredths. Costs are synthetic.

The direct solver minimises M times the flight count plus C, where M is one plus the sum of all nonnegative job fees in integer hundredths. This gives the same ordering as the two objectives because no possible saving in C can outweigh one extra flight.

Flight priority is a design choice motivated by limited dispatches. Also report the cheapest plan under the same two-flight cap with no flight priority. Make the trade-off visible.

# 7 Determine when zero or one flight suffices

**Key observation.** Once a row has been filtered by source and geometry, each of its alternatives needs at most two additional trips. A pair contains two raw frames, each with at most one parent trip. The cost of processing may still couple many rows.

## Separate the flight decision from the processing bill

For each remaining bundle store its additional trip set and its processing jobs. Do not throw away the processing jobs. The trip projection answers which sets could work with unlimited eligible processing. Restore the complete alternatives before minimising payment.

| Record      | How to construct it for each unmet row                                                                                                     |
|-------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| Replay flag | True if at least one bundle needs no further trip. A previously flown frame available for new processing qualifies.                        |
| Sᵣ          | Every additional trip that can support this row without a second flight. The successful pair can use one existing frame and one new frame. |
| Eᵣ          | Every unordered pair of additional trips appearing jointly in a surviving bundle. Keep both trip IDs, including when neither works alone.  |
| U           | All rows with no replay-only option. Each such row must use at least one additional trip.                                                  |

## Proposition 1. Exact single-flight feasibility

If U is empty, processing alone suffices. Otherwise a solution using one new flight exists precisely when the intersection below is nonempty.

$S{\  = \ \bigcap}_{r \in U}\ S_{r}$

**Proof.** A feasible single flight must serve every row that lacks a replay option, so it belongs to every listed set. Conversely, choose a common flight and one supporting bundle for each row. Use replay-only bundles elsewhere. Their union is feasible because eligible jobs can coexist and each prerequisite is included. This proves both directions.

## An explanation that the verifier can check

When the intersection is empty, remove a row if emptiness persists without it. Iterate until no row can be removed. Return the remaining row IDs, allowed trips and catalogue version. This conflict is inclusion-minimal. Other conflicts may contain fewer rows. Never present it as proof that no two-flight repair exists.

# 8 Determine when two flights suffice

If the single-flight test fails, consider each permissible first trip a. For each row in U, list which other trip b can complete that row. Nᵣ(a) is the set of neighbours of a in Eᵣ. Use a fixed order and retain b greater than a to avoid duplicates.

| What the first trip does | Allowed second trips for that row                                                                                  |
|--------------------------|--------------------------------------------------------------------------------------------------------------------|
| a belongs to Sᵣ          | Any remaining trip. The row already has a supporting bundle using a.                                               |
| a does not belong to Sᵣ  | All trips in Sᵣ, plus the neighbours Nᵣ(a). A second trip can work alone or can form a new compatible pair with a. |

## Proposition 2. Exact enumeration under two dispatches

Intersect the allowed second-trip sets across all rows in U. Every surviving ordered choice gives a feasible pair, and every feasible pair appears once.

**Proof.** Project one valid supporting bundle for a row onto the chosen trips. Its trip set must be empty, the first trip, the second trip or both. The empty case is already handled by the replay flag. The two cases in the table cover all remaining possibilities. Conversely, the union of one surviving bundle per row is feasible under the assumptions on p. 7. The ordering removes the duplicate orientation.

## Worked example

Two panels have no replay option. Panel 1 accepts either A or B. Panel 2 accepts only C. No flight serves both. A third panel needs an image pair formed jointly by B and C, with no single-flight option. Only the pair B and C works for all three. Ignoring the paired option would reject the only repair.

## Complexity and boundaries

For m candidate trips, u rows and machine words of w bits, a dense bitset implementation takes at most order m × u × ceil(m / w) word operations after indexing, plus output. Sparse or dense storage should be benchmarked. Worst-case output is quadratic. Pricing the processing jobs can still require exponential search.

If every row has some bundle yet no pair survives, more than two flights are required under the fixed catalogue. The proof assumes successful jobs, no shared-capacity conflict and no global cost limit. A deadline, battery coupling, mutually exclusive jobs or missing archive entries can invalidate a sufficiency claim.

# 9 Price the repair and control execution

## Conditional processing search

**1. Fix a trip choice.** Keep all bundles whose trip prerequisites fit. Strip the flight jobs. A row now offers one or more processing sets of size zero, one or two. Remove duplicate and strictly larger sets only within that row. A row with a free alternative is already covered.

**2. Find a verified upper bound.** Select the processing bundle with the lowest incremental fee per newly covered row. Break ties by fee and stable job mask. Remove redundant jobs in descending price order. Verify the complete proposal independently.

**3. Improve or certify.** Branch on a row with few alternatives. In each unsatisfied row, take the cheapest residual bundle and the union of all its possible jobs. Pack rows with disjoint unions and add their minimum fees. These rows cannot share any unpaid job, so their sum is a valid lower bound. Prune only branches that cannot improve the best cost.

**4. Compare all minimum-flight choices.** Skip a route if the flight charge alone already meets the incumbent price. Return the cheapest verified proposal. A cost proof requires every potentially improving choice to close. A search cap produces an unresolved cost unless the remaining bounds already exclude improvement.

## Agent policy once a proposal is ready

| State or event           | Required next action                                                                                                                       |
|--------------------------|--------------------------------------------------------------------------------------------------------------------------------------------|
| Before dispatch          | Read the registry version again. Verify prerequisites, remaining dispatch allowance and the complete proposed plan. Execute one ready job. |
| Successful receipt       | Record the output, charge the fee and test all required panels from actual successful receipts. Reuse unaffected work.                     |
| Processing failure       | Pay the attempt fee, block that processor–raw job and replan. Keep the raw frame.                                                          |
| Flight failure           | Charge the attempt and consume a dispatch. Block its raw frames and descendants. Recompute with the remaining allowance.                   |
| No admissible completion | Return the reason, affected rows, best verified state and paid work. Never mark a hypothetical repair as completed.                        |

**Small tests.** Exhaustive subset enumeration confirmed 83 feasible cases and 45 infeasible cases with at most one flight. With two flights allowed, it confirmed 115 feasible cases and 13 infeasible cases on the same 128 synthetic job graphs.

The notebook implements the planner, successful-action experiments and four small execution traces. A general failure simulator and a versioned authority service remain implementation tasks.

# 10 Development results before dispatch

The original static problem is retained as a second use of the repair method. Begin with the trip-aware greedy proposal. Temporarily remove one or two unexecuted trips and their dependent jobs. Hold the remaining selections fixed. Try to restore every required row using processing and at most one new flight. Accept only a verified strict improvement.

| Prior variation set | Maps | Cheaper | Mean saving | Median saving |
|---------------------|------|---------|-------------|---------------|
| 50 panels           | 8    | 7       | 4.90%       | 3.22%         |
| 100 panels          | 8    | 8       | 7.03%       | 6.64%         |

The tested policy made two rounds of exchanges with a 32-node processing cap per priced choice. It improved 15 of 16 previously seen proposals and tied once. Because it starts from the comparator and rejects worse solutions, a nonnegative saving is built in. These results do not establish an equal-time advantage.

## New calibration farms with paired inputs

Eight new 64-panel farms each used four conditions. Both route sets shared the same panel geometry, stored imagery, retained frames, block routes and service fees. Only route availability and dispatch price varied. Six of the 32 conditions were structurally impossible and remain recorded.

| Route options  | Dispatch | Feasible | Saving vs trip greedy | Gain vs simple pricing |
|----------------|----------|----------|-----------------------|------------------------|
| Block          | 4        | 6 / 8    | 0.47%                 | 0.02%                  |
| Block          | 20       | 6 / 8    | 1.25%                 | 0.07%                  |
| Block and band | 4        | 7 / 8    | 7.41%                 | 0.13%                  |
| Block and band | 20       | 7 / 8    | 6.40%                 | 0.08%                  |

Source Development records, legacy.csv and paired.csv. Percentages are mean within-map savings on feasible cases. The comparator in the last column uses the same exchanges with greedy processing only.

## What these data support

Route choice deserves the main attention. Across 26 feasible conditions the extra pricing search improved seven results, tied 18 and worsened one after subsequent exchanges. Its mean advantage was 0.08%. On the six farms feasible in all four cells, the band savings were 7.38% and 6.51%. The pattern is exploratory. The study still needs a time-matched local search.

# 11 Recovery after a source withdrawal

For each of the same eight calibration farms, create one ordinary mission with block and band trips at dispatch fee 20. Withdraw each of four cameras and three services in separate copies of that mission. Keep the raw archive and successful work. The resulting 56 decisions are clustered within eight farms.

<img src="media/image1.png" style="width:6.22in;height:2.23935in" />

Figure 1. Cumulative number of restorable missions by permitted action. Ratios are counts within each source type. Each later bar includes every cheaper flight-count tier.

**Outcome.** Three missions remained valid. Eight more could be repaired by processing alone, 13 needed one flight and 23 needed two. Eight required more than two flights. One could not be restored by the catalogue at all. These are simulated planning results under successful job execution.

## Independent checks and one discrepancy

A second formulation rebuilt raw-pair geometry and used binary job decisions. It agreed on all 47 feasible minimum flight counts and the nine cases with no repair inside the two-flight cap. It shares the original visibility matrix. Agreement cannot establish physical camera accuracy.

The 32-node limit left two feasible costs unproved. One was already optimal. The other cost 22 units against the reference optimum of 20. A separate 4,096-node pass closed both without changing flight count. Preserve both passes in the tables. A fixed deadline must include any follow-up.

For the 31 cases where one trip was insufficient but the catalogue could work, the two-flight search retained 597 of 26,721 possible pairs. An independent row-based scan returned the same sets. The filter excludes 97.77% of candidate pairs. Runtime still needs a matched test.

Source REFLY v2 development records in responses, extension, milp, route_check and followup. A count of 47 / 56 describes feasibility under this generator and policy, not success against real attacks.

# 12 Freeze the confirmatory study before testing

**Primary question.** Does the proposed search reduce time to a verified minimum-flight, minimum-cost decision relative to direct mixed-integer optimisation, with comparable rates of conclusive answers? The mechanism question is whether intersecting partner sets outperforms a strong direct scan of flight pairs.

## Map generation and pairing

Use tilted panels with 2.2 m horizontal and 6 m row spacing, tilt 25°, positional jitter up to 0.2 m and farm rotation up to 10°. Require all four corners in a 60° field of view, range at most 16 m and incidence at most 65°. Preserve 20°–75° pair separation. The basic generator omits occlusion. Test obstruction separately.

Generate one common farm, survey, assignment of processor fees and retained raw archive per map. Use independent random streams for geometry, archives, fees, added routes and outcomes. Use full 2 × 4 blocks with three shots and bands spanning two or four complete blocks with two shots per block. The old ten-column layout truncated one nominal four-block route to three.

For each camera, sample a historic survey rectangle covering 50–80% of the site. Use a 12 m grid at 11–13 m altitude and sample the specified fraction of historic raw frames without replacement. Keep all new raw frames until the epoch ends.

| Split            | Proposed scope                                           | Use and separation                                                                                                                 |
|------------------|----------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| Development      | All inspected maps, including eight new farms            | Debugging and hypothesis formation. Keep these identifiers out of inferential results.                                             |
| Timing pilot     | 32 additional farms, four per stratum                    | Measure runtime variance, check feasibility and freeze caps, sample size and time budget. Namespace refly2-time.                   |
| Primary test     | 144 farms in eight strata, 18 per stratum                | 64 or 128 panels, balanced or concentrated services, 25% or 75% retention. Four cameras and three services. Namespace refly2-test. |
| Secondary static | First six farms per stratum from the fixed primary order | 48 farms × four route and dispatch conditions. Subset results are correlated with the primary experiment.                          |
| Execution stress | 48 separate farms, six per stratum                       | Three paired outcome draws per source. Namespace refly2-stress. Never promote this split to confirmation.                          |

Primary layouts are 4 × 16 and 8 × 16. Assign a 0.8 share to one random concentrated service and 0.1 to each other service. The primary catalogue includes bands and uses dispatch fee 20. Hold the farm fixed across all seven source withdrawals.

# 13 Baselines and ablation experiments

Generate the nominal plan once per farm using trip-aware greedy and ordinary coverage. Share the paid job list, source registry and archive with all methods. Charge all method-specific compilation, solving and verification. Compare from the same state and with the same two-flight allowance.

| Method                   | Implementation                                                                                                                                                 | Question answered                                                       |
|--------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------|
| Proposed search          | Test replay, intersect single-trip options, then intersect second-trip options. Price only the smallest feasible tier.                                         | How quickly can the agent justify the decision?                         |
| Direct job MILP          | Use one binary variable per job. Bound product availability by the surviving job and parent trip. Require a compatible pair per panel. Cap new flights at two. | Primary comparator and reference cost when closed.                      |
| Row-based exact scan     | Record a bit per row covered by replay, each trip and each trip pair. Check the union for each candidate and run the same pricing code.                        | Does the proposed filtering help beyond a strong bitset implementation? |
| Trip-aware greedy repair | Keep all surviving work. Choose affordable trips by newly satisfied rows per cost, prune and verify. Report unresolved if it cannot repair.                    | How much does an inexpensive policy recover?                            |
| Pair-cover local search  | Start from the identical greedy proposal. Under a common deadline, try trip exchanges and reprice the affected rows without the intersection filter.           | Static comparison against an adapted local-search method.               |
| No archive replay        | Disable only alternative processing of retained historic frames. Preserve valid products and fresh-trip options.                                               | How often does replay reduce flight count?                              |
| Greedy pricing only      | Fix the trip test and use only the processing heuristic. Compare with 32 nodes and the escalation rule.                                                        | Does extra cost search justify its runtime?                             |
| No partner edges         | Ignore bundles requiring two new trips, then test the output with the real verifier. Use only as a diagnostic ablation.                                        | How often would this shortcut falsely refuse?                           |

## Interpret each comparison on its own terms

Use the exact comparators for the primary timing claim. Heuristics supply feasible solutions and may lack proofs. Report their time to first valid proposal, cost, number of flights and completion separately. A replay-disabled policy has fewer actions. Its difference measures the value of the option.

# 14 Outcomes, uncertainty and decision rules

## Primary endpoint

From a common recorded state, start the timer before source filtering. Stop after verification of a conclusive result. A conclusive result proves either the minimum feasible flight count and least additional cost at that count, or infeasibility within the cap. An affordable incumbent with an open bound is useful but unresolved for this endpoint.

Use a provisional deadline of 10 seconds per method and source. Record the deadline for an unresolved run. Divide by the deadline for a score from 0 to 1. For each map average the seven paired differences, comparator score minus proposed score. Average maps within each stratum, then weight all eight strata equally. Positive values favour the proposed method.

## Account for cases that cannot be completed

Keep catalogue-infeasible and over-cap cases as valid decisions when their proofs are correct. Report their counts separately from mission completion. If a nominal plan cannot be produced, log that farm as a start failure for every policy, give each the capped score and retain it in the denominator. A false certificate stops the claim and triggers investigation.

## Precision and practical significance

Use 10,000 paired bootstrap draws with seed 72931. Resample farms within strata, carrying all withdrawals and policies together. Report point estimates and percentile 95% intervals. For the main comparison require an estimated advantage of at least 0.05 deadline units, a lower limit above zero and a lower limit above −0.02 for the conclusive fraction of the proposed method minus that of the comparator. At ten seconds, 0.05 corresponds to half a second.

Use the independent timing pilot to estimate the pooled within-stratum standard deviation s of paired farm scores. Target a half-width of 0.03. Use at least 144 farms or (1.96 × s / 0.03)² rounded upward to a multiple of eight, whichever is larger. Check conclusive-fraction precision separately. Freeze the final number before inspecting test outcomes.

## Limit the claims

Report the row-scan comparison in full. If it matches or beats the intersection search, limit any speed claim to the supported comparator. A conclusive answer is different from a repaired mission. Report both. Secondary effects by cause, archive size and layout are descriptive. Include signed cost differences when a baseline costs zero.

The thresholds are proposed design choices. Use absolute times as well as capped scores and publish the count affected by censoring. The sample-size calculation estimates precision, not guaranteed power.

# 15 Colab implementation and compute budget

Open **REFLY_v2_Colab.ipynb** in [<u>Google Colab</u>](https://research.google.com/colaboratory/faq.html). Select a CPU runtime and run all cells. The default mode tests the optimiser, runs the agent examples and analyses the included development records. Change RECOMPUTE in section 1 to “one farm” or “all farms” to regenerate simulations.

| Module             | Implemented in v2                                                                                                                  | Required before confirmation                                                                                            |
|--------------------|------------------------------------------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------------------------------------------------------|
| Scenes and labels  | make_scene, paired_panel, compile_scene and lost_jobs                                                                              | Add the 128-panel grid, independent random streams for every factor, canonical action IDs and occlusion tests.          |
| Feasibility        | RepairIndex.project, obstruction, route_frontier and row_scan                                                                      | Persist row witnesses for successful and impossible cases. Check each conflict against the original scene and registry. |
| Payment and proof  | processing_search, repair, price_routes and exact_followup                                                                         | Add a wall deadline, interruption-safe incumbent, explicit bound log and identical timer rules for all solvers.         |
| Independent model  | direct_milp and crosscheck use [<u>SciPy MILP</u>](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html). | Rebuild visibility from corners independently. Test solver tolerances, zero-cost cases and cold starts.                 |
| Agent and recovery | response_demo, after_loss and two_trip_extension                                                                                   | Generalise receipt validation, replay revocation events against a new registry version and simulate action failures.    |
| Evaluation         | paired_study, dev_map and summaries                                                                                                | Build a restartable run ledger, fixed evaluation manifest, inferential pipeline and plots from raw records.             |

## Plan around measured CPU time

The provisional main design has 144 × 7 = 1,008 decisions per policy. Three exact approaches require 3,024 runs. At ten seconds each, the deadline allowance is 8.4 CPU hours, excluding common preparation and logging. Split into batches of four farms with persistent checkpoints. Recalculate after the timing pilot. No continuous Colab session is assumed.

The stress design adds 48 × 7 × 3 = 1,008 episodes per policy. The static subset adds 192 map conditions per policy. These are separate costs. Save raw results before rendering tables. Run sequentially on a matched CPU, limit numerical threads and rotate policy order.

# 16 Execution, evidence and verification

## Stress the autonomous decisions

Use pre-generated draws keyed by farm, replicate, action, event and epoch. Each method observes only the result of the job it actually calls. Start with 0.85 trip success and 0.90 processor success. These are simulation settings. Charge failed work. Test a shared bad-frame event, one processor outage and an occluder as separate stress conditions.

Recompute the remaining plan after each result. Do not allow more than two dispatch attempts. An unsuccessful dispatch consumes its slot. A failed processing job is blocked while its original raw survives. Stop after a verified completion, a justified refusal, budget expiry or a timeout. Preserve each status.

| Check                    | Expected behaviour                                                                                                                                                              |
|--------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Replay or duplicate      | Two copies of one raw remain one viewpoint. Alternative processing can recover service eligibility but cannot create another camera origin.                                     |
| Retroactive withdrawal   | Invalidate every affected derivative even after earlier acceptance. Reject stale completion tokens. Test an unrelated valid record as a control.                                |
| Geometry and epochs      | Inspect the 20° and 75° boundaries and values just outside. Reject points behind the camera, degenerate rays, stale captures and blocked corners.                               |
| One-trip obstruction     | Recompute each reported trip set from the full catalogue, confirm empty intersection and confirm that removing any listed row restores a common candidate.                      |
| Two-trip refusal         | Recompute every possible pair using a different representation. If a row has no bundle even with all jobs available, classify it separately.                                    |
| Bounds and timeouts      | A node or time cap alone never proves infeasibility. Report proof status independently from a feasible receipt-backed plan.                                                     |
| Independent verification | Require selected processing jobs to have successful parent trips, correct fees and valid raw IDs. Rebuild coverage directly without reading the planner’s list of omitted rows. |

## Release gate

Any false success or false definitive refusal blocks release. Save the minimal failing case and rerun affected methods. If exposure to test outcomes influences a method change, retain the original comparison and reserve new maps for confirmation.

# 17 Reproducibility and deliverables

The notebook is a working method prototype with an embedded development snapshot. REFLY_v2_Evidence.zip preserves the observed results, search record and identifiers. Its records are for inspection and regression. The publication experiment needs the additional run ledger below.

| File or record | Required contents                                                                                                                                                    |
|----------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| manifest.json  | Study version, code digest, frozen configuration, stratum, seed namespace, inputs, policy versions and numerical environment.                                        |
| scene.json     | Panel corners, normals, camera parameters, occluders, home, pose and route IDs, original raw identity, trusted processor and retention state.                        |
| jobs.csv       | Action, prerequisites, active sources, fee, attempt number, produced records, status and affected child jobs.                                                        |
| events.jsonl   | Source withdrawal and time, registry version, planned action, successful receipt or failure, paid cost, remaining dispatches and stop reason.                        |
| proofs.jsonl   | Version, chosen pair and supporting receipts for every panel, or negative evidence for every permitted flight count. Keep solver bounds separate.                    |
| runs.csv       | Farm, source, method and replicate, eligibility and verification, planning time, time to first plan, time to proof, flight count, cost, search cap and final status. |

## Batch discipline

Generate all expected keys in advance. Include the full configuration and algorithm hashes in each directory name. Write a temporary file, validate its schema and checksum, then rename atomically. Only reuse a completed record if all hashes match. Compare observed and expected keys before any summary. Never overwrite another configuration under the same filename.

## Tables and figures for the paper

Show a worked recovery case and the partner-set diagram. Report how many cases needed zero, one, two or more flights by source type. Include the full timing distribution, capped paired estimates, cost gaps to the reference, effect of processor replay and the frequency of unsupported closure attempts. Include a failure case and one map where the simpler comparator wins.

Archive the notebook, environment, generator, seed manifest, raw decisions and a script rebuilding every reported table. Exclude private account paths. Mark scenario probabilities and costs as assumptions. Provide a data and code availability statement.

# 18 Schedule and submission decision

The schedule assumes one researcher, synthetic data and CPU-only development. The proposed submission target is 12 March 2027, leaving 19 days before the collection closes.

| Dates          | Research and engineering                                                                    | Exit condition                                                                         |
|----------------|---------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------|
| 18–24 Dec 2026 | Review closest papers, reproduce v2, inspect the two cost follow-ups.                       | Confirm the exact problem definition, contribution boundary and development evidence.  |
| 25 Dec–7 Jan   | Implement multi-size scenes, trusted logs and independent geometry tests.                   | All original obligations are retained. Negative cases cannot close a mission.          |
| 8–14 Jan 2027  | Complete the direct scan, MILP, heuristic and local-search comparisons under one timer.     | Identical inputs and cost conventions. Compare legal actions and timeouts.             |
| 15–21 Jan      | Run the independent timing pilot. Freeze the claim, final sample size, deadline and hashes. | Confirm that the question is measurable on a Colab CPU. Record all changes.            |
| 22 Jan–4 Feb   | Run primary policies and verify results in batches.                                         | Every expected key and refusal accounted for. Investigate any disagreement.            |
| 5–15 Feb       | Run failure episodes, static exchange comparisons and ablations.                            | Report execution separately from planning and quantify all omitted capabilities.       |
| 16–28 Feb      | Write the method, proof, results, limitations and related work.                             | Reproduce every table. Have a second reader check the proof and scope.                 |
| 1–12 Mar       | Re-run a clean sample, package code and decide whether to submit.                           | Submit only if evidence shows a demonstrable advance and all claims match their tests. |

## Target and fallback

The [<u>Discover Robotics author guidelines</u>](https://link.springer.com/journal/44430/submission-guidelines) recognise Methodology articles and require a well-tested advance. The [<u>Trustworthy Robotics collection</u>](https://link.springer.com/collections/eaccdddheg) lists 31 March 2027 and includes resilient planning. Use an abstract under 250 words and explain the computational contribution in the cover letter.

If the direct reference matches the proposed implementation, report that result. Focus further work on an independently demonstrated advantage in verification or recovery. Avoid a broad priority claim. If no clear advance survives, postpone submission and keep the benchmark and counterexamples as development assets.

Check the live author instructions, fees, collection availability, disclosure rules and institutional requirements immediately before submission. No submission or preregistration has been made.
