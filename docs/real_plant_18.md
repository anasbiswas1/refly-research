# REFLY | Real plant, REFLY on the PV Hawk maps (notebook 18)

Written before the run, after notebook 17 and before any of the measures below were computed.

## The case

- **Panels.** Modules found in both PV Hawk maps. The two maps are joined by the shift that best overlays their module centres (closest points, starting from GPS, with the match radius shrinking from 3 m to 0.5 m); a module of scan A and one of scan B that are each other's nearest and closer than 0.5 m are one panel. Panel positions come from the map of scan B. Modules found in only one map are counted and left out.
- **Stored images.** Every keyframe that OpenSfM placed, in both scans. Scan A and scan B are the two cameras of the paper (same camera model, two flights). All frames are kept, so every frame can be reprocessed.
- **Services.** Service A is the PV Hawk detector: before the event every stored frame has its service A product at no further cost. Service B is Segment Anything (ViT-H, public weights, no training), at 2.0 per frame, the middle processing fee of the paper.
- **Views.** REFLY's view rule with the real camera: a panel is viewed in a frame when its four corners project inside the 640 × 512 image with the camera calibration OpenSfM estimated, in front of the camera, and the panel is seen at most 65° from its normal. The real camera replaces the synthetic field of view and range limit: the operator flew at the camera's working distance. A pair is two views from different flights 20° to 75° apart, as in the paper.
- **New flights.** REFLY's trip rule over the real rows: rows are found from gaps wider than 1.5 m across the direction the modules face; each row is cut into blocks 8.8 m long (four synthetic panel spacings); each block has one candidate trip per camera with three shots spread ±3 m along the block, 4 to 6 m out in front of it and 8 to 10 m above it, drawn with a fixed seed. Trip prices follow the paper: dispatch 20, 0.5 per metre, 1 per shot, from a take-off point 5 m in front of the plant. New-flight images are virtual: they enter the plan but cannot be checked with real images.
- **Event.** Service A is revoked. All its products are discarded. Panels that keep no valid pair, even with new flights, are counted and left out of the plan.

## Measures

- **M1, views against detections.** Over every stored frame and panel: of the views the rule counts, how many in 100 have a real PV Hawk detection of that module in that frame (the module's track appears in the frame); and of the real detections, how many in 100 the rule counts. Reported per scan and for both.
- **M2, the plan.** REFLY's plan after the event, as in the paper (fewest new flights first, then the cheapest reprocessing, with the two-flight extension when one flight is not enough): frames reprocessed, new flights, price and planning time. For reference: the exact optimum (the paper's direct MILP, 120 s; not run when it would hold more than two million pair variables, which this machine cannot build safely), the paper's trip-aware greedy, and reprocessing every stored frame that views a panel.
- **M3, replay with real images.** Service B runs on every stored frame in the plan. A planned view is recovered when a module-shaped service B outline (it fills at least 75 in 100 of its rotated rectangle and is at most three times as long as wide) overlaps the panel's projected outline with intersection over union at least 0.5. A panel is confirmed when it has two recovered views forming a valid pair. Views that service B did not recover are removed, and REFLY replans for the panels still open with the frames already processed kept; at most three rounds. Reported per round: frames added, views planned and recovered, panels confirmed, cost.

Frames are converted for service B by stretching each 16-bit thermal frame between its 1st and 99th percentile to 8-bit grey. Service B runs with Segment Anything's default automatic settings.

## Figure

At 600 dpi: (a) the plant with panels coloured by whether they ended confirmed and the reprocessed frames; (b) the reprocessed frame with the most planned views, with the planned views and the service B outlines drawn on the real thermal image.

## If service B does poorly

If fewer than half of the planned views are recovered in round one, a second way of running service B is tried and reported next to the first: the frame enlarged twice before Segment Anything, with 64 points per side. The first way is never dropped from the report.
