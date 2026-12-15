# Engineering Notes — Reproducible Verification & CI Experiments

Practical, zero-dependency or minimal-dependency engineering tutorials and verification harnesses by **Osuke Aso** (osukeaso). Every note includes a self-contained reproducible script tested on Python 3.12.

## Published Notes

1. **[A white preview missed a broken PNG. A byte check rejected a good one.](./notes/01-png-equivalence-ci/README.md)**
   - Reproducing byte-level, RGBA-sample-level, and composited-preview equivalence traps in CI asset pipelines (experiment.py).
2. **[Catch misdirected PDF links in CI after adding a cover sheet](./notes/02-pdf-navigation-ci/README.md)**
   - Verifying PDF internal /Dest object references, physical page indices, logical /PageLabels, and printed footers automatically in CI (experiment.py).