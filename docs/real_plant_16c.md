# REFLY | Real plant, the cause of the failing PV Hawk test (notebook 16c)

Written after notebook 16b and before this run.

Notebook 16b found that PV Hawk selects the same frames and writes the same OpenSfM configuration as the authors' test data, but that its images differ strongly from the authors' copies (lowest PSNR 25.25 dB). PV Hawk's history suggests a cause. The authors' reference images were last made on 20 January 2022 (commit `a45fd35`, "add back test data"). On 26 January 2022, commit `a92923e` changed one argument in `extractor/mapping/prepare_opensfm.py`, from `undistort=True` to `undistort=False`, so that OpenSfM receives the original images instead of undistorted ones. That change is part of release v1.0.0 and of the image; the reference images were not made again.

## Check

`prepare_opensfm.run` runs once more with the settings of the test, with `Capture.get_frame` called with `undistort=True` as before commit `a92923e`. Each image is compared with the authors' copy as in notebook 16b.

## Finding

The failing test is explained by reference images older than the released code when every image is identical byte for byte to the authors' copy or has a PSNR of at least 40 dB against it. Otherwise it is not explained. This notebook records the finding only. The no-go decisions of notebooks 16 and 16b stay as they are.
