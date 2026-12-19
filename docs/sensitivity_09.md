# REFLY | Service recovery under different flight rules

These are separate sensitivity analyses identified in the [frozen study](freeze_04.md). The implementation details below were written after the planning study. Use the same 144 synthetic farms and all 432 service withdrawals. Each case begins with its original paid mission. Verify the original scene digest, surviving work and policy exclusions. The outcome is a valid plan assuming successful jobs. Keep the simulation of execution failures separate.

## Comparisons

1. **Original.** Reproduce the paired results from notebook 05. Both policies have at most two new flights. REFLY may replay eligible retained images. Reassign-and-refly may keep valid products and process only new frames. An open price in notebook 05 stays open there. Notebook 06 records a later proof for that plan.
2. **Repeat routes.** Keep the cap and REFLY unchanged. For reassign-and-refly, add one full-price copy of every route flown in the paid mission. Use fresh job, trip and raw identities. Preserve geometry, camera identity and all processing charges. A repeat cannot supply a different camera by itself. Rebuild corner visibility. Compare the original and expanded results on their common cases and identify newly feasible cases separately.
3. **No dispatch cap.** Use the original one-use catalogue for both policies. Permit any number of available new trips. A finite catalogue can still leave a panel without a legal pair. Keep this outcome separate from a two-flight refusal. No repeated routes enter this comparison.
4. **Lower fee.** Reproduce the original matched comparison in notebook 06 by changing each new dispatch fee from 20 to 4. Hold the paid mission fixed. Since flight count comes first, a constant change per trip shifts all prices equally at any fixed tier. Do not combine this change with the others.

## Exact supplementary calculation

Minimise trip count, then minimise incremental price over all solutions at that count. Drop a panel only when a surviving pair already covers it. For a given raw image, a free surviving product dominates processing. Otherwise use the cheapest permitted derivative. All eligible alternatives for that raw have the same parent and pair geometry. The model assumes no service capacities or diversity requirements on processors. Remove supersets within a panel and duplicate requirements across panels.

First project each pair onto its new trips. Then use the original bundles of new trips and processing jobs at the proved count. At either stage choose binary job indicators. Assign one unit of nonnegative weight to the witnesses of each panel. For each job the weights of that panel's witnesses needing the job must sum to at most its indicator. Thus any positive weight implies every required job is selected. Conversely, a qualifying witness can take all the weight. Jobs shared by several panels are paid for once. At the price stage positive job costs exclude unused children and parents.

Require zero requested relative solver gap, integral job decisions within the frozen tolerance, a matching dual bound and a separate check of raw coverage, parents, exclusions and the integer bill. An empty requirement means structural infeasibility. No remaining requirements means zero new jobs. A solver limit is unresolved and stops release. It never counts as a refusal. Recheck every repeat result against the original exact bounded search. The two-second clock is not used here. No result changes notebook 05.

## Reporting

Show all scheduled and both-solved counts, exclusive outcomes, neither, ties and adverse results. Savings are comparator minus REFLY on joint solutions. Do not substitute zeros for impossible cases. Show affected cases separately. Keep original and expanded denominators visible. Report signed differences by farm and whole-farm descriptive 95% intervals from 10,000 stratified resamples using the original seed. Draw the same farms across all comparisons and recompute ratios of totals. Report undefined draws. These scenarios reuse observations and give no new independent confirmation. The difference between policies reflects access to replay and does not isolate the planner's advantage over greedy.
