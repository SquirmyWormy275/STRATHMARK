# ADR-001: Within-Competitor Fixed Effects for Diameter Elasticity

- **Status:** Accepted (`prediction-v2-core-20260207`)
- **Date:** 2026-12-23

## Context

In Prediction Engine V2's initial single-stage Huber-Ridge population model (`f0550d0`), log finish time was regressed jointly on event intercepts, `log(diameter_mm / 300)`, six standardized wood-property features, and gender contrasts across all historical cuts. Because competition organizers assign larger blocks to elite axemen and smaller blocks to novices, pooling across competitors created a textbook **Simpson's paradox**: Standing Block diameter elasticity estimated **`-0.0295`** (predicting faster times on larger logs) and Underhand estimated **`+0.0351`** (near zero, versus physical scaling of roughly `~1.7–2.2`).

## Decision

Split population fitting in [`strathmark/prediction_v2.py`](../../strathmark/prediction_v2.py) (`_fit_population_coefficients`) into two stages:

1. **Stage 1 (within-competitor fixed effects):** Within each `(competitor_id, event)` group with multiple observations, demean `log(time_seconds)`, `log(diameter_mm / 300)`, all 6 standardized wood properties, and `species_missing`. Fit Huber-IRLS ridge (`DIAMETER_WITHIN_RIDGE = 0.10` on diameter; `RIDGE_PENALTY = 10.0` on wood controls) and clip diameter elasticity to the physical domain `[0.0, 3.0]`. Controlling for wood properties inside Stage 1 prevents cross-show species shifts from leaking into the within-competitor diameter slope.
2. **Stage 2 (population baseline):** Subtract the Stage 1 diameter contribution from `log(time_seconds)` and fit event intercepts, wood properties, and event-by-gender contrasts via Huber-IRLS ridge (`RIDGE_PENALTY = 10.0`).

## Consequences

- **Physical validity restored:** `log_diameter_SB` moved from `-0.0295` to **`+1.6963`** and `log_diameter_UH` from `+0.0351` to **`+2.2042`** (controlled wood effects lowered `SB` from `+1.9025` in the naive demean-only pass).
- **Strong generalization:** Selection MAE improved from `25.58 s` to **`24.60 s`** (`n=231`); locked future test (`n=128`) achieved **`16.40 s` MAE** (`+20.06%` vs. `20.52 s` strict incumbent) and improved Median AE from `4.74 s` to **`4.55 s`** with `95.3%` 90%-interval coverage.
- **Trade-off accepted:** Locked MAE shifted slightly (`16.13 s -> 16.40 s`) because the model no longer exploits a spurious skill-diameter correlation that breaks whenever a competitor is assigned a non-typical block size.
- **Scope:** Zero new runtime dependencies; artifact schema (`strathmark.prediction-v2-core`, v2) remains backward compatible.
