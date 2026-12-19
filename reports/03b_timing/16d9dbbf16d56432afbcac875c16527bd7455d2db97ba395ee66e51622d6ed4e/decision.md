# REFLY · Timing pilot 03b decision

**PROVISIONAL** · 32 synthetic farms · 992 scheduled measurements · 992 starts.

These measurements inform the study design. They provide no independent confirmation. No test farms were generated.

## Prior cases

The Colab run of 03 stopped on HOLD. The original measurements stay unchanged. The separate regression check matched 6 of 6 prices to an independent solver with the same action set.

Regression input version — cbef97e8cc2350ad27155e5f02601dc684c1fef7fc67a89a7f25caff54234dbc. These cases contribute no fresh observations.

Only the exact enumerators use the reduced processing search. Each run starts with an empty cache. Both greedy policies and the binary reference keep their earlier implementations.

## Resource choices

Selected deadline in seconds — 2. Provisional number of farms — 144.

At the full ceiling, 0 workers timed out. 0 scheduled measurements had no valid initial mission.

Estimated timed CPU hours for all seven methods on seven source withdrawals per confirmation farm — 0.387. Add scene generation, worker startup, file operations, stress tests and separate sensitivity runs.

The estimate scales the observed mean capped time within each source type. Colab hardware and runtime availability can change it.

## Development comparisons

At 2 seconds, the service comparison with reassign-and-refly had 34 joint verified plans, including 34 joint cost proofs. The mean paired savings were 0.824 flights and 39.875 synthetic cost units.

REFLY alone returned a plan on 46 events. Reassign-and-refly alone did so on 0 events. Both lacked a plan on 16 events.

The original greedy rival recorded 4 missed repairs, 4 cases with extra flights and 0 censored cases without a plan. The three-start variant recorded 4 missed repairs, 4 cases with extra flights and 1 censored cases without a plan. Both remain in the study.

A valid incumbent can have an open price. A missed repair requires a greedy refusal with an available verified REFLY plan. A deadline without a plan remains a separate operational failure.

## Reference checks

- binary agreed on all 128 jointly closed cases out of 128 started paired events at the ceiling. It reached proof earlier on 1.

- scan agreed on all 128 jointly closed cases out of 128 started paired events at the ceiling. It reached proof earlier on 47.

## Rules for the next stage

Use the paired service flight and cost differences on joint verified successes. Report exclusive recoveries and the full denominator. For a minimum-cost claim require both proofs.

Use the original greedy policy as the main rival. Run the three-start method and direct references under the same deadline. Compare the two-flight actions separately from any unrestricted sensitivity.

Keep all eight strata balanced and resample whole farms. The sample-size calculation uses the four specified precision targets. A zero pilot variance does not guarantee a precise test estimate.

Retain invalid starts and unresolved cases. Keep repeats out of the effect estimates. The timed worker includes loss-specific compilation, search and validation. Angular visibility is independently rebuilt in shared scene preparation.

Preserve the manifest and balanced method rotation. The process records the first verified proposal it can expose. The binary solver exposes its incumbent only on return. A hard-killed call can therefore have no recorded incumbent.

Review unmatched references, censored records, effect sizes and compute feasibility before a separate confirmation notebook. A provisional choice is not authorisation to open the test split.

## Reproducibility

Timing namespace — refly3-time-r2. Reserved namespaces — refly3-test and refly3-stress.

Measurement contract — e1dd17e7958e89e86048f1cb29ad4458b87f9e4230e7e951d0e0caff67056178

Source of analysis — retry_report.py, SHA-256 b646954f07a7a44a1b2bae2bc9e4a34deaf2745c242218323205767e7152f004

Earlier case checks — regression.csv, digest 12a19238c717b2e835516216b354026a346cf0c1ec66f8d60f7f3e9559e66acf

Result ID — 16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e

Tables and traces — reports/03b_timing/16d9dbbf16d56432afbcac875c16527bd7455d2db97ba395ee66e51622d6ed4e/
