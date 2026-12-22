# REFLY | Real plant, PV Hawk on both scans (notebook 17)

Written before the run.

Notebook 16 recorded a no-go because one of PV Hawk's 43 tests failed. Notebooks 16b and 16c showed that this test compares against reference images made on 20 January 2022, before a one-line change in PV Hawk's released code (commit `a92923e`), and that with the earlier setting the images are identical byte for byte. On that finding the author decided to continue (20 December 2026). The records of notebooks 16 and 16b stay as they are.

## What runs

PV Hawk at commit `12f58b419999a52af00ea35dacd79dae652be3f1`, inside its image `lubo1994/pv-hawk:v1.0.0`, as in notebook 16. Each scan is one group, configured as in PV Hawk's documentation for several sectors:

- scan A as `double_rows` (frames 0 to 2,541) and scan B as `single_rows` (frames 0 to 5,295), both with `cam_params_dir: calibration/camera_8hz/parameters` and `ir_or_rgb: ir`;
- `prepare_opensfm.select_frames_mode: gps_visual`;
- `opensfm.matching_gps_distance: 15`, `align_method: orientation_prior`, `align_orientation_prior: vertical`.

Every other setting is PV Hawk's default. The steps run in this order for each scan: GPS interpolation, module segmentation, tracking, module quadrilaterals, OpenSfM preparation, OpenSfM (extract metadata, detect features, match features, create tracks, reconstruct), module triangulation and its refinement. Module cropping is not needed and does not run.

Segmentation uses the GPU when the container can use it (7,836 frames); the other steps run on the CPU.

## Resuming

After each step its output folders are archived on Drive with a record of the step's time. A new session restores the finished steps and continues with the first unfinished one.

## Checks

For each scan: frames processed by the detector, detections, module tracks, keyframes selected for OpenSfM, keyframes in the largest reconstruction, and modules triangulated and refined.

Notebook 18 may start when, for both scans, the largest reconstruction holds at least 80 in 100 selected keyframes and at least 100 modules are refined. The distance from each module centre of scan A to the nearest module centre of scan B is reported but is not part of this rule: it shows how closely the GPS alignment brings the two maps together.
