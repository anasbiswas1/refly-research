# REFLY | Refusal groups

Written before the run. It adds a short, checkable reason to every refusal that needs more flights than the budget allows, and measures what this changes. The planning study, the scale study and their results are read-only.

## The reason

A panel needs a new trip when none of its legal pairs can be completed from stored frames and surviving work. Each legal pair needs one or two new trips. The panel's trip support is the set of new trips in its smallest trip sets: a two-trip set that contains a one-trip set of the same panel is left out. If k such panels have trip supports that share no trip, every repair flies at least k new trips: any trip set of a panel contains one of its smallest trip sets, so each panel needs a trip from its own support, and no trip serves two of them. A group of k panels of this kind is a refusal group.

- Finding a group: panels are taken in order of smallest support first and kept when they share no trip with the panels already kept. If this gives fewer panels than the budget plus one, a search over the same supports looks for a group of exactly that size.
- Checking a group: the coordinator rebuilds every group panel's legal pairs from the raw frames, with the independently rebuilt visibility, and confirms that each pair needs a new trip and that the supports rebuilt in this way share no trip. This check does not use the compiled options that produced the group.
- A refusal for a missing legal pair is checked by rebuilding that panel's pairs from the raw frames and finding none.
- When no group of the budget plus one exists, the refusal falls back to the full independent check used so far, which tries every pair of trips.

Under the two-flight limit this replaces the full check in REFLY and in the row scan whenever a group of three panels is found. Plans, prices and refusal reasons do not change; only the check before a refusal changes.

## Cases

- Planning study: all 1,008 withdrawals (432 service, 576 camera) on the 144 frozen farms, with REFLY's permissions. The two-flight outcomes and the uncapped flight counts are read from the committed reports of notebooks 05 and 09.
- Scale study: the 177 started withdrawals on the 60 farms of notebook 11. Outcomes and uncapped flight counts are read from the committed records of notebook 11.

## Census (untimed)

For every withdrawal: the panels that need a new trip, the group, whether the independent check confirms it, and the time to find and check it. For every refusal: whether a group of three or more panels was found and confirmed. Where the uncapped count k* is known: whether the group size equals k*, and the sum of group sizes against the sum of k*. A group larger than k* would contradict the reasoning above and is recorded as an issue.

## Timed calls

On the 177 scale withdrawals, REFLY and the row scan under the two-flight limit, with the new refusal check, in the harness of notebook 11: one killable worker per call, one solver thread, 30 seconds of wall time from the fork including compilation, read at 2 and 30 seconds. The call order alternates between the two methods by withdrawal.

- The processor must be the model recorded by notebook 11, so that the times compare with the notebook 11 times of the other methods. On a different model the engine stops before timing.
- Every answer must equal the notebook 11 answer of the same method when both are proved. Every refusal for more than two flights must carry a certificate event, and every group in it is checked again outside the worker.

## Outcomes

- Census by study, withdrawal type and farm size: refusals, groups of three or more, confirmed groups, group size against k*, time to find and check.
- Timed calls by farm size: answers within 2 and 30 seconds, median and maximum seconds, next to the notebook 11 values of the same method; identical answers.
- A figure of one refusal group on a scale farm, and the scale figure of notebook 11 redrawn with the new REFLY and row-scan times.
