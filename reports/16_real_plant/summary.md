# Real plant data and PV Hawk software (notebook 16)

Decision: **no-go**.

- PV Hawk's own tests did not all pass in the container

## Data

- Scan A: 2541 thermal frames, 2021-10-11T10:29:44 to 10:35:23, about 105.4 m by 73.5 m.
- Scan B: 5295 thermal frames, 2021-10-11T10:15:38 to 10:27:24, about 104.2 m by 82.4 m.

## PV Hawk tests

43 tests, verdict FAILED, exit code 1, 10.8 min on the CPU inside `lubo1994/pv-hawk:v1.0.0`.

## Detector time

- GPU: 0.501 s per frame, 1.09 h for both scans
- CPU: 6.934 s per frame, 15.09 h for both scans
- Same detection count on GPU and CPU in 100 of 100 frames.

Container: lubo1994/pv-hawk:v1.0.0, exec mode F3, TensorFlow bash, GPU used inside: True.
