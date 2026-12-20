# REFLY | Real plant, the one failing PV Hawk test (notebook 16b)

Written after notebook 16 and before this run.

Notebook 16 ran PV Hawk's 43 unit and integration tests inside its own image on the CPU. 42 passed. `tests.integration.test_prepare_opensfm` failed at its first check, which compares the JPEG images that PV Hawk writes for OpenSfM byte for byte with the authors' copies in `tests/integration/data/mapping/cluster_000000/images`. Under the notebook 16 rule this is a no-go, and that record stays as it is. This notebook asks whether the failure is a different encoding of the same images or a pipeline failure.

## Checks

1. `prepare_opensfm.run` runs inside the container with exactly the settings of the test, on the test frames.
2. The same frames must be selected: the set of image names equals the authors' set.
3. For every image, the decoded pixels are compared with the authors' copy: the largest difference in grey levels, the share of pixels that differ, and the peak signal-to-noise ratio (PSNR).
4. The rest of the test runs as written: `exif_overrides.json`, `camera_models_overrides.json` and `config.yaml` are compared with DeepDiff at a tolerance of 1e-5, and `selected_images.avi` must exist.
5. The Python and TensorFlow versions inside the image are recorded again; notebook 16 recorded udocker's banner in their place.

## Amended decision

Go when checks 2 and 4 pass, every image has a PSNR of at least 40 dB against the authors' copy (a difference too small to see), and the notebook 16 conditions on the downloads and on the detector time hold. Otherwise the no-go stands and the case study stops.
