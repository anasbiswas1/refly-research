# REFLY | Service recovery after revocation

[Study release](../05_confirmation/summary.md) · [Frozen protocol](../../docs/freeze_04.md)

These are planned repairs on 144 synthetic farms. Each planner had 2 seconds per withdrawal and could use at most 2 new flights. All 7,056 records were replayed. The independent checks covered 3,728 valid proposals and 3,520 final plans, plus all claimed minimum flight counts and exact refusals. This run did not execute a flight.

## Two distinct comparisons

REFLY returned a verified plan on 351 of 432 service withdrawals. Reassign-and-refly did so on 151. Only REFLY returned a plan on 200, only its rival on 0, and neither on 81. The gain per 100 withdrawals was 46.2963 (95% interval 42.5926 to 49.7685).

Among the 151 matched cases, both costs were proved on 151. REFLY used 89 flights versus 199 and cost 4,648.11 versus 10,694.35 synthetic units. Mean flights saved were 0.7285 (95% interval 0.6200 to 0.8333). Mean cost saved was 40.0413 (95% interval 34.3891 to 45.7953). There were 52 exact ties, 0 increases in flights and 0 increases in total price. We assign no savings value to the 281 unmatched cases. Of 407 events that broke coverage, 126 were matched. On these matches the mean savings were 0.8730 flights and 47.9860 units.

Reassign-and-refly has a smaller action set. The trip-aware greedy policy has the same replay rights as REFLY. It used extra flights on 24 and refused on 27 of 351 REFLY successes. The combined percentage was 14.5299 (95% interval 11.4611 to 17.7650). The three-start version used extra flights on 23 and refused on 27. On 300 equal-flight matches with trip-aware greedy the mean cost difference was 0.3515 units.

## Mechanism and scope

Flight charges account for 6,042.24 of 6,046.24 saved units. Net processing savings were 4.00 units. Processing was more expensive under REFLY in 17 matches. Group counts for the plans by image source are descriptive because tied plans can use different jobs. Camera withdrawals are secondary. REFLY added 44.0 plans on 576 events and saved 0.1436 flights on 195 matches.

The nominal mission and recovery catalogue are fixed. Flights can be used once. The estimates concern successful execution. Correlated outages, execution failures and a larger flight budget remain separate questions.

## Separate checks

At a lower dispatch fee of 4 instead of 20, the mean matched cost saving is 28.3857. Repricing changes every plan at a given flight count by the same amount. The lower fee applies only to new flights after the withdrawal.

Case `128_P1_a_0` had a minimum of 2 flights and bounds of 138.43 to 178.43 at two seconds. The separate binary solve proved 178.43 units. The follow-up used a solver limit of 30 seconds. The frozen price remains open. No later result contributes to the main comparison.

## Files

- [Paired totals](paired_totals.csv) and [flight pairs](flight_pairs.csv) report support, ties and failures. A blank value indicates no estimate.
- [Flight budgets](budgets.csv), [replay use](replay_use.csv) and [job counts](plan_components.csv) describe mechanisms. Costs ending in 100 are integer hundredths.
- [Service farms](service_farms.csv) keeps all farms, including those with no matched outcomes. [Examples](examples.csv) uses the first eligible event per example type.
- [Fee sensitivity](fee_sensitivity.csv) and [binary follow-up](supplementary_binary.csv) are supplementary.
- [Recovery figure](../../figures/06_confirmation/service_recovery.pdf) and [farm differences](../../figures/06_confirmation/farm_differences.pdf) show the two comparisons and the distribution across farms.

Input release `775865f924f72060e248c1636b0cf6e2ddc1891359fcdb932cbbbf805f34aac0`. All intervals use the frozen stratified bootstrap with 10,000 draws of whole farms.
