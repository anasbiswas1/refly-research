# refly-research

REFLY (working name): recovery of multi-drone inspection evidence after a camera or an image-processing service
loses trust. A solar farm has already been inspected when the operator withdraws one camera or one processing
service. Every image pair that depends on the withdrawn source stops counting. The coordinator decides whether the
surviving evidence still covers every panel, whether stored raw images can be processed again on a trusted service,
or whether one or two new flights are needed, and it returns a checkable reason when no permitted repair exists.

## Layout
- `notebooks/` numbered, independently runnable; each ends with the standard commit cell
- `src/` shared modules; `config.py` holds every path and constant
- `reports/` result files written by the notebook that produced them; `reports/dev_v2/` and `reports/go_no_go/`
  hold the earlier development evidence unchanged
- `figures/` paper figures
- `docs/` the research plan (`plan_v2.md`) and the design log of decisions taken after it
- `archive/` earlier standalone notebooks, kept unchanged for reference
- `tests/` CPU tests (`python -m pytest -q tests`)

All scenes, costs and outcomes are synthetic. No physical drone is used.

## License
MIT
