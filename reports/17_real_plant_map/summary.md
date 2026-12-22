# Real plant, PV Hawk on both scans (notebook 17)

Gate for notebook 18: **go**.

- Both reconstructions hold at least 80 in 100 keyframes and both scans have at least 100 refined modules.

| Measure | Scan A | Scan B |
|---|---:|---:|
| frames | 2541 | 5295 |
| frames with detections | 2541 | 5274 |
| detections | 83894 | 39854 |
| tracks | 2397 | 2385 |
| keyframes selected | 768 | 2361 |
| keyframes largest | 768 | 2361 |
| reconstructions | 1 | 1 |
| modules triangulated | 2377 | 2373 |
| modules refined | 2377 | 2373 |

Nearest module centre of scan B for each of the 2377 modules of scan A: median 0.633 m, 90th percentile 1.184 m (GPS alignment only).

Step times (min): double_rows interpolate_gps 0.04, double_rows segment 20.88, double_rows track 44.81, double_rows quadrilaterals 6.27, double_rows prepare_opensfm 39.4, double_rows opensfm 63.84, double_rows triangulate 1.32, double_rows refine 0.87, single_rows interpolate_gps 0.03, single_rows segment 19.6, single_rows track 25.53, single_rows quadrilaterals 3.66, single_rows prepare_opensfm 21.01, single_rows opensfm 440.74, single_rows triangulate 2.03, single_rows refine 1.98
