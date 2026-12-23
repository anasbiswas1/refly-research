# REFLY | Real plant, the whole plant (notebook 19)

Written before the run, after notebook 18 and before any of the measures below were computed.

## Why this notebook

Notebook 18 paired the modules of the two PV Hawk maps by nearest centre within 0.5 m after one shift. That rule is not safe on this plant. Modules sit 1.01 m apart along a line, and after the shift the map of scan A lies 0.7 to 1.4 m east of the map of scan B in most lines, so a module's nearest partner is often its neighbour. Counted by line and position on the committed maps of notebook 17, 337 of the 1,332 pairs of notebook 18 join the same module and 977 join a module with its neighbour.

The measures of notebook 18 that are taken view by view (views against detections, views recovered by the second service) use each scan's own map and do not depend on the pairing. Its panel results (the plan and the confirmed panels) do, and this notebook replaces them. The records of notebooks 16 to 18 stay as they are. This notebook also adds what notebook 18 left open: the comparison with flying again, the exact flight count when stored frames are missing, and a bound on the price.

## Names

As in the paper: the two scans are cameras A and B (the same camera model on two flights), the PV Hawk detector is service P0 and Segment Anything is service P1. Notebook 18 called them scans A and B and services A and B.

## Panels

- **Place of a module.** In each map the modules are sorted into lines: a module is chained to the next module along the line (0.5 to 5.5 module spacings ahead and less than 0.6 m to the side). Chains of fewer than 10 modules are counted and left out. Lines are numbered from the south, and lines less than 3 m apart form a row. A module's position is counted from the west end of its line, with room left where a module is missing. A line that lacks an end module is placed against the other line of its row in the same map.
- **Panel.** A module of camera A and a module of camera B with the same line and the same position are one panel. Modules without a partner are counted and left out.
- **Stop.** The notebook stops if the two maps do not have the same lines and rows.

## Checks of the matching

Both checks try shifts of -2 to +2 positions between the two maps along each line. Shift 0 is the matching above; shift +1 or -1 is what pairing by nearest centre produced in most lines.

1. **Spacing.** On lines complete in both maps, the gaps between neighbouring modules, each divided by the line's median gap, are correlated between the maps at each shift. Reported per line, with the number of lines whose best shift is 0. This check uses the maps only.
2. **Thermal images.** For every stored frame, the brightness of each viewed panel is the median raw thermal value inside its projected outline shrunk to 0.6 of its size, minus the frame's median over its viewed panels. A panel's value for a camera is the median over the frames of that camera that view it. Along each line the values are detrended with a running median over 9 positions, and the two cameras are correlated at each shift. This check uses the images.

The thermal check is decisive when the mean correlation over the lines at the best shift is at least 0.2 and at least 0.05 above the next shift. Decisive at shift 0: the matching stands. Decisive at another shift: the notebook stops before planning and reports. Not decisive: the matching stands on the rule above and the summary says that the images could not decide.

The pairs of notebook 18 are rebuilt with its rule and counted against the places, for the record.

## The case

- **Stored images, services, event.** As in notebook 18. Every keyframe that OpenSfM placed is a stored image. Each has its P0 product at no further cost, and P1 reprocesses a stored frame for 2.0. P0 is revoked and all its products are discarded.
- **Positions.** Each map keeps its own module positions for its own frames. Panel positions come from the map of camera B. Each camera A frame is carried into the map of camera B by the rotation and shift that best overlay the centres of the panels it views (a shift alone when it views fewer than three panels or panels on one straight line). The distance left after this fit is reported.
- **Views.** REFLY's view rule with the real camera, as in notebook 18: the four corners inside the 640 x 512 image with the calibration OpenSfM estimated, in front of the camera, at most 65 degrees from the panel's normal. A pair is two views from different cameras 20 to 75 degrees apart.
- **Independent views.** The views are rebuilt a second time with OpenCV's own projection. Planning uses the views on which both agree, and every plan is checked on the rebuilt views.
- **New flights.** The paper's trip catalogue over the real rows. A row is cut into blocks; per camera there is one trip with three shots over every block (spread 3 m to either side along the block) and one trip over every two and every four neighbouring blocks (two shots per block, 2.5 m to either side). Every shot stands 4 to 6 m in front of its block and 8 to 10 m above it and aims at it, drawn with a fixed seed. A trip costs 20 plus 0.5 per metre plus 1 per shot from a take-off point 5 m in front of the plant. Blocks are 6.6 m long instead of the paper's 8.8 m, because the real camera sees about 45 degrees along the row and the paper's camera 60 degrees (8.8 x 45 / 60 = 6.6). Notebook 18 had the single-block trips only. New-flight images are virtual: they enter plans but cannot be checked with real images.
- **Left out.** Panels that keep no valid pair, even with new flights, are counted and left out.

## Measures

- **M1, views against detections.** As in notebook 18, on the whole plant.
- **M2, the plan with every stored frame kept.** REFLY without a flight limit, as in the paper's larger-farm study. The flight count comes from the paper's count program (HiGHS, one thread, at most 120 s) and is exact. The price at that count comes from the paper's price program, at most 300 s in all; when no trip is flown, the panels split into groups that share no job and each group is priced on its own. Where the program is still open, the plan is the one found by the paper's price search (greedy start, then branch and bound under its node cap), and the solver's lower bound is reported with it. The time to the flight count is reported on its own. For reference: trip-aware greedy without a flight limit; reprocessing every stored frame that views a panel; flying again, which is the same count and price with new images only; and the MILP of the larger-farm study with 120 s. If some panels have no valid pair from new images alone, flying again is counted on the panels it can repair and those panels are reported.
- **M3, replay with real images.** As in notebook 18: P1 runs on every stored frame of REFLY's plan; a planned view is recovered when a module-shaped P1 outline overlaps the panel's projected outline with intersection over union at least 0.5; a panel is confirmed when it has two recovered views forming a valid pair; views not recovered are removed and REFLY replans for the open panels with the processed frames kept, for at most three rounds. P1 outlines saved by notebook 18 are reused, since they depend only on the frame. The second way of running P1 is tried only if round one recovers fewer than half of the planned views.
- **M4, fewer stored frames.** The same event with only 0.75 or 0.25 of the stored frames kept, the two levels of the paper's design, ten random draws each with fixed seeds. A frame that is not kept cannot be reprocessed. For each draw: REFLY's exact flight count (the count program, at most 30 s) and the flights of trip-aware greedy without a limit. Flying again does not use stored frames, so its count is the one of M2. Planning only.

## Figures

At 600 dpi, in the house style of the paper's figures: (1) the steps of the case; (2) A, the plant with the panels coloured by whether they ended confirmed and the reprocessed frames; B, the reprocessed frame that views the most panels, with the planned views and the P1 outlines on the thermal image.

## Records

The evidence index is updated to the manuscript's current tables and figures.

## Amendment after the first run (23 December 2026)

In the first run on the real plant the count program for flying again was still open after its 120 s, and the table of M4 could not be built. No limit, measure or rule above is changed. Where a count program is open, the records now give the solver's lower bound on the flights and the flight count of the best plan the program had found, and the flights saved against flying again are measured from the lower bound.
