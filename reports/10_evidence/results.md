# Reprocess or Refly?

## Recovering inspection coverage after service revocation

A registry withdraws a processing service after a paid inspection. Its products lose validity. Trusted raw images can still be processed by other services. Each panel needs two eligible views from different cameras. REFLY first checks the surviving evidence. For panels needing work, it tests replay, a common trip, then compatible pairs of trips. At the smallest feasible flight count it prices the shared work and independently checks the proposed repair.

The reassign-and-refly policy retains valid products but requires fresh acquisition for any new processing. It uses the same exact flight search. This comparison measures the value of replay. Trip-aware greedy can use the same images as REFLY and tests the contribution of the search procedure.

## How to read the estimates

The planning study assumes successful actions. The execution study charges every attempt, including failures. Each comparison counts extra plans or completions over all scheduled cases. Each saving is the comparator minus REFLY on joint successes, including ties. No cost or flight count is imputed to a missing plan. Parentheses give 95% intervals from 10,000 paired resamples of whole farms within strata. The sensitivity and execution intervals are descriptive.

## Verified plans after service revocation

With two seconds and at most two new flights, REFLY found 351 verified plans and reassign-and-refly found 151. Only REFLY succeeded in 200 cases, only its rival in 0, and neither in 81. The gain per 100 was 46.30 (42.59 to 49.77).  
*P1 · All 432 withdrawals on 144 planning farms* · [contrasts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/contrasts.csv) · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/estimates.csv)

On 105 farms with shared successes, REFLY required 89 flights against 199. It saved 110 flights and 6,046.24 cost units. Mean savings per pair were 0.728 (0.620 to 0.833) flights and 40.04 (34.39 to 45.80) units. Both prices were proved on every pair.  
*P2 · 151 pairs with verified plans from both policies, including ties* · [paired totals](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/paired_totals.csv) · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/estimates.csv)

REFLY needed fewer flights in 86 pairs and the same number in 65. Both flights and price tied in 52. Flight charges accounted for 6,042.24 of the total saving and processing accounted for 4.00.  
*P3 · 151 shared successes* · [flight pairs](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/flight_pairs.csv) · [paired totals](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/paired_totals.csv) · [contrasts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/contrasts.csv)

Allowing replay of mission images added 93 plans. Adding the historic survey next supplied 107 more. Of 133 zero-flight REFLY plans, 25 already met coverage and 108 needed only processing.  
*P4 · 432 cases under nested permissions* · [budgets](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/budgets.csv) · [paired totals](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/paired_totals.csv) · [method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/method_counts.csv)

With identical replay rights, trip-aware greedy used extra flights on 24 cases and declined 27. Together these account for 51 cases, or 14.53 (11.46 to 17.77) per 100. Three starts reduced the combined count to 50. On 300 equal-flight pairs the single-start mean cost gap was 0.3515 units in favour of REFLY.  
*P5 · 351 events with a verified REFLY plan* · [contrasts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/contrasts.csv) · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/estimates.csv)

REFLY proved 350 prices in time. The bounds on 128_P1_a_0 were 138.43 to 178.43. A separate binary solve later proved 178.43. We retain the original time limit and the open price in the timed analysis.  
*P6 · 351 verified REFLY plans at the two-second deadline* · [open prices](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/open_prices.csv) · [supplementary binary](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/supplementary_binary.csv)

After camera loss REFLY found 239 plans and reassign-and-refly found 195. Mean savings over 195 shared successes were 0.144 flights and 9.96 cost units.  
*P7 · 576 camera withdrawals on the same farms, secondary analysis* · [method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/05_confirmation/method_counts.csv) · [paired totals](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/06_confirmation/paired_totals.csv)

## Sensitivity to dispatch rules

Allowing fresh trips over previously paid routes increased the baseline count from 151 to 152. REFLY retained 351 plans.  
*S1 · Same 432 service withdrawals with full-price repeats* · [comparisons](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/comparisons.csv) · [repeat changes](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/repeat_changes.csv)

Without the flight limit the gap in available plans fell to 1. Across 431 shared successes REFLY saved 1,089 flights. The original 151 pairs still saved 110. The other 280 pairs contributed 979. The larger mean reflects a change in which cases enter the comparison.  
*S2 · Same 432 withdrawals without a cap, one use per trip* · [comparisons](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/comparisons.csv) · [unlimited subsets](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/unlimited_subsets.csv)

The mean cost saving fell to 28.39 units. On farm 1, service P2, REFLY used one fewer flight and cost 11.02 units more. Minimising flights first can increase total cost.  
*S3 · 151 matched pairs with a dispatch fee of 4 instead of 20* · [comparisons](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/comparisons.csv) · [adverse](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/09_sensitivity/adverse.csv)

## Simulated execution with failed actions

REFLY completed 351 cases, greedy 305 and reassign-and-refly 103. Across 102 joint completions with reassign-and-refly, REFLY saved 67 attempted flights and 3,715.90 charged units.  
*E1 · 432 independent-failure cases on a separate 48-farm sample* · [method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/method_counts.csv) · [contrasts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/contrasts.csv)

The gain over greedy ranged from 7.41 to 10.88 completions per 100. REFLY incurred higher average charges on scheduled cases in all four conditions. Every 95% interval for cost savings on shared completions with greedy included zero.  
*E2 · 432 scheduled cases per condition, four conditions on the same farms* · [estimates](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/estimates.csv) · [method counts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/method_counts.csv)

After exposure REFLY completed 148 of 372 cases and reassign-and-refly completed none of 102. The policies influenced exposure. All 15 shared successes needed no action, so savings after exposure cannot be estimated.  
*E3 · Second withdrawal after the first action* · [registry exposure](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/registry_exposure.csv) · [contrasts](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/07_execution/contrasts.csv)

Among 279 pairs with the same first receipt and withdrawal state, only REFLY completed 26 and only greedy completed 1. This selected subset cannot establish a causal effect.  
*E4 · Exploratory comparison in the second-withdrawal condition* · [greedy stages](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/08_execution/greedy_stages.csv) · [paired cases](https://github.com/anasbiswas1/refly-research/blob/6cbc33e51f2856143086997a8860c584c5089f86/reports/08_execution/paired_cases.csv)

## Limits on interpretation

The registry identifies the revoked service. This study assumes trustworthy records and a fixed catalogue of trips. It measures neither compromise detection nor safe flight in the field. All prices are synthetic. The camera comparison is secondary. The timing results depend on the processor, deadline and instance mix. A timeout alone cannot certify infeasibility.

The planning and independent-failure studies both yielded 351 out of 432 for REFLY. Their farms, outcomes and denominators differ. Keep these estimates separate. The flight-rule comparisons reuse the planning farms. The breakdown by first action is exploratory. No development farm contributes to the estimates.
