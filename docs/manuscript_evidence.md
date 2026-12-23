# REFLY manuscript evidence

[Source revision 6cbc33e](https://github.com/anasbiswas1/refly-research/tree/6cbc33e51f2856143086997a8860c584c5089f86) · [Results](../reports/10_evidence/results.md) · [Claim sources](../reports/10_evidence/claims.csv) · [Input checksums](../reports/10_evidence/sources.csv)

The six main tables and five supplementary tables are editable. Include the booktabs and graphicx packages for the LaTeX fragments. Vector figures and PNG previews show the same data. Figures from earlier releases retain their original files.

## Tables

- **T1** Verified recovery plans after a service withdrawal · [CSV](../reports/10_evidence/tables/T1_planners.csv) · [LaTeX](../reports/10_evidence/tables/T1_planners.tex)
- **T2** Savings on jointly verified service plans · [CSV](../reports/10_evidence/tables/T2_savings.csv) · [LaTeX](../reports/10_evidence/tables/T2_savings.tex)
- **T3** Planning with identical replay permissions · [CSV](../reports/10_evidence/tables/T3_greedy.csv) · [LaTeX](../reports/10_evidence/tables/T3_greedy.tex)
- **T4** Changing one flight rule at a time · [CSV](../reports/10_evidence/tables/T4_sensitivity.csv) · [LaTeX](../reports/10_evidence/tables/T4_sensitivity.tex)
- **T5** Verified simulated recoveries under a two-flight limit · [CSV](../reports/10_evidence/tables/T5_execution.csv) · [LaTeX](../reports/10_evidence/tables/T5_execution.tex)
- **T6** Charges on all cases and joint completions · [CSV](../reports/10_evidence/tables/T6_charges.csv) · [LaTeX](../reports/10_evidence/tables/T6_charges.tex)
- **S1** Secondary comparison after a camera withdrawal · [CSV](../reports/10_evidence/tables/S1_camera.csv) · [LaTeX](../reports/10_evidence/tables/S1_camera.tex)
- **S2** Planning times and proof status · [CSV](../reports/10_evidence/tables/S2_timing.csv) · [LaTeX](../reports/10_evidence/tables/S2_timing.tex)
- **S3** Exposure to the second withdrawal · [CSV](../reports/10_evidence/tables/S3_registry.csv) · [LaTeX](../reports/10_evidence/tables/S3_registry.tex)
- **S4** Where the net gain over greedy arose · [CSV](../reports/10_evidence/tables/S4_stages.csv) · [LaTeX](../reports/10_evidence/tables/S4_stages.tex)
- **S5** Supported plans by access to images and flight allowance · [CSV](../reports/10_evidence/tables/S5_replay.csv) · [LaTeX](../reports/10_evidence/tables/S5_replay.tex)

[View all tables and source links](../reports/10_evidence/tables.md)

## Figures

**Figure 1.** Minimum-flight recovery. Each required panel needs two distinct trusted views. Failure of an exhaustive flight test differs from an interrupted price search. [PDF](../figures/10_evidence/method.pdf) · [PNG](../figures/10_evidence/method.png)

**Figure 2.** Paired service results. Rows show REFLY and columns show reassign-and-refly. Only the upper left three-by-three block contributes to the savings estimates. [PDF](../figures/10_evidence/flight_pairs.pdf) · [PNG](../figures/10_evidence/flight_pairs.png)

**Figure 3.** Service recovery under the original two-flight allowance. All planning cases are synthetic. [PDF](../figures/06_confirmation/service_recovery.pdf) · [PNG](../figures/06_confirmation/service_recovery.png)

**Figure 4.** Variation across planning farms. Shared cases and additional plans answer separate questions. [PDF](../figures/06_confirmation/farm_differences.pdf) · [PNG](../figures/06_confirmation/farm_differences.png)

**Figure 5.** Plans available as the flight limit changes. The curve uses the original farms and the one-use catalogue. [PDF](../figures/09_sensitivity/flight_limits.pdf) · [PNG](../figures/09_sensitivity/flight_limits.png)

**Figure 6.** Paired simulated completions on the separate execution farms. Each condition reuses the same farms. [PDF](../figures/08_execution/completion_gain.pdf) · [PNG](../figures/08_execution/completion_gain.png)

**Figure 7.** Exploratory breakdown of simulated completions by when greedy declined or both policies started. [PDF](../figures/08_execution/greedy_stages.pdf) · [PNG](../figures/08_execution/greedy_stages.png)

## Reading order

Start with the paired flight and cost results. Use the equal-permission greedy comparison to discuss the search algorithm. Report the uncapped analysis alongside the two-flight result. Use the separate execution sample to discuss what happens when actions fail.

Rebuild with notebook 10 after restoring releases 04 through 09. The portable package includes the source tables. Full traces, receipt logs, code and tests are available at the source revision.

## Later studies and the current manuscript figures

<!-- figures-15 -->

The list above follows the notebook 10 numbering. Notebooks 11 to 15 added these releases:

- [Scale study (notebook 11)](../reports/11_scale/summary.md): 60 farms of 128 to 2,048 panels, timed REFLY, row scan and MILP calls.
- [Paper figures (notebook 12)](../figures/12_paper/figures.json): first versions of the manuscript figures.
- [Refusal groups (notebook 13)](../reports/13_refusal_groups/summary.md): a checkable reason for each refusal and the re-timed two-flight calls.
- [Figures in the house style (notebook 14)](../reports/14_house/figures.json): first redraw.
- [Figures, second pass (notebook 15)](../reports/15_house/figures.json): the figures below.

The current manuscript uses these files:

- **Figure 1.** The REFLY procedure. [PDF](../figures/15_house/framework.pdf) · [PNG](../figures/15_house/framework.png)
- **Figure 2.** The flight test on farm 4. [PDF](../figures/15_house/flight_test.pdf) · [PNG](../figures/15_house/flight_test.png)
- **Figure 3.** Farm 4 plan view. [PDF](../figures/15_house/farm4.pdf) · [PNG](../figures/15_house/farm4.png)
- **Figure 4.** New flights for the same withdrawal. [PDF](../figures/15_house/pairs.pdf) · [PNG](../figures/15_house/pairs.png)
- **Figure 5.** The flight budget. [PDF](../figures/15_house/budget.pdf) · [PNG](../figures/15_house/budget.png)
- **Figure 6.** Larger farms. [PDF](../figures/15_house/scale.pdf) · [PNG](../figures/15_house/scale.png)
- **Figure 7.** A refusal group. [PDF](../figures/15_house/groups.pdf) · [PNG](../figures/15_house/groups.png)

<!-- manuscript-19 -->

## The manuscript's tables and figures

The table numbers at the top of this page follow notebook 10. The manuscript now numbers its tables and figures as
below; each line names the records that hold the numbers.

- **Table 1.** Planning outcomes at two seconds. [CSV](../reports/10_evidence/tables/T1_planners.csv)
- **Table 2.** Incremental work on the paired successes. [CSV](../reports/10_evidence/tables/T2_savings.csv)
- **Table 3.** Larger farms without a flight limit. [CSV](../reports/11_scale/no_limit.csv)
- **Table 4.** Refusal groups in both studies. [CSV](../reports/13_refusal_groups/census_table.csv)
- **Table 5.** Answers on the larger farms by method. [Two-flight limit](../reports/11_scale/two_flight.csv) · [No limit](../reports/11_scale/no_limit.csv) · [Timed again with refusal groups](../reports/13_refusal_groups/summary.md)
- **Table 6.** Verified completions under simulated failures. [CSV](../reports/10_evidence/tables/T5_execution.csv)
- **Table 7.** The real plant after P0 is revoked: the plans and the replay. [Plans](../reports/19_real_plant_full/plan.csv) · [Replay](../reports/19_real_plant_full/replay.csv)
- **Table 8.** The real plant with fewer stored frames. [Summary](../reports/19_real_plant_full/fewer_frames.csv) · [Draws](../reports/19_real_plant_full/draws.csv)
- **Table S1.** Service withdrawals by farm design. [Per-farm records](../reports/06_confirmation/service_farms.csv)
- **Table S2.** Planning times and proof status. [CSV](../reports/10_evidence/tables/S2_timing.csv)
- **Table S3.** Changing one flight rule at a time. [CSV](../reports/10_evidence/tables/T4_sensitivity.csv)
- **Table S4.** Charges on all cases and joint completions. [CSV](../reports/10_evidence/tables/T6_charges.csv)
- **Figures 1 to 7.** As listed above (notebook 15).
- **Figure 8.** The steps of the real-plant case. [PDF](../figures/19_real_plant_full/real_plant_steps.pdf) · [PNG](../figures/19_real_plant_full/real_plant_steps.png)
- **Figure 9.** The real plant after the replay. [PDF](../figures/19_real_plant_full/real_plant_full.pdf) · [PNG](../figures/19_real_plant_full/real_plant_full.png)

Real-plant records: [notebook 17, the maps](../reports/17_real_plant_map/summary.md) · [notebook 18, first case](../reports/18_real_plant_case/summary.md) · [notebook 19, the whole plant](../reports/19_real_plant_full/summary.md). Notebook 18 paired modules by nearest centre; notebook 19 shows that this joined most modules with their neighbour and replaces its panel results.
