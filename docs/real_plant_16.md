# REFLY | Real solar plant, data and PV Hawk software (notebook 16)

Written before the run. This notebook decides whether the real-plant case study can go ahead. It changes no earlier study.

## Data

All files come from release v1.0.0 of PV Hawk (Bommes et al., arXiv:2204.02733; dataset DOI 10.57702/lwm1dwuj), an open tool that maps solar modules from drone thermal video. Sizes are those the release served on 20 December 2026.

| File | Bytes | Content |
|---|---:|---|
| example_data_double_row.zip | 827,819,368 | Scan A: 2,541 thermal frames over pairs of rows, with GPS |
| example_data_single_row.zip | 1,603,268,275 | Scan B: 5,295 thermal frames of the same twelve rows, one row at a time, with GPS |
| mask_rcnn_pv_modules_0120.h5 | 255,859,176 | The published module detector for thermal frames |
| mask_rcnn_pv_modules_rgb_0059.h5 | 255,858,144 | The detector for colour frames, loaded by the PV Hawk tests only |

A file counts as downloaded when its size matches the table. Its SHA-256 is recorded on first download and checked again in later sessions. Each scan must hold the frame count above.

## Software

- PV Hawk source at commit `12f58b419999a52af00ea35dacd79dae652be3f1` (the latest commit; same Python packages as the release).
- PV Hawk's own Docker image `lubo1994/pv-hawk:v1.0.0`, Docker Hub digest `sha256:d36c95736e26645aed34173433a9d935f395a4ad1dfd6e087beadc38dc4106cc`, run without Docker through udocker 1.3.17. The image carries Python 3.6, TensorFlow 1.15 and the compiled OpenSfM that PV Hawk needs.
- The source is copied into the container except `extractor/mapping/OpenSfM`, which keeps the image's compiled copy, as PV Hawk's own instructions do with a Docker volume.

## Checks

1. PV Hawk's unit and integration tests run inside the container on the CPU, where the authors made their test data. A test passes or fails exactly as `unittest` reports it.
2. The detector runs on the first 20 and the first 100 frames of scan A, on the GPU when the image's TensorFlow can use the GPU Colab assigns, and always on the CPU. The time per frame is the difference between the two runs divided by 80, so loading the model is left out. The detection counts per frame of the two processors are compared.
3. The projected detector time for both scans is the time per frame times 7,836 frames, on the faster processor.

## Decision

Go when every file is downloaded, every PV Hawk test passes, and the projected detector time is at most 8 hours. Otherwise no-go: the notebook reports which condition failed and the case study stops there. PV Hawk's pipeline is not rewritten.

After a go, notebook 17 runs PV Hawk on both scans (detection, tracking, camera positions, module positions) and notebook 18 runs REFLY on the real plant.
