# ADR-002: Causal Promotion Gates and V3 / LLM Quarantine

- **Status:** Accepted
- **Date:** 2026-12-23

## Context

STRATHMARK ships a trusted V2 hierarchical core alongside an experimental V3 adaptive-ensemble release candidate (`3.0.0rc14`: Formula + CatBoost multi-quantile hierarchy + optional local three-family LLM council). Without hard causal and statistical promotion gates, complex ensembles or LLM components risk silently replacing a well-calibrated baseline based on in-sample tuning, noisy small-sample differences, or available-subset selection bias.

## Decision

Enforce strict pre-registered promotion gates and hard runtime isolation between V2 production authority and experimental candidates:

1. **Pre-frozen causal gates:** Any V2 residual learner or V3 successor must beat the matched baseline on a locked, strictly future chronological window (`>= 100` rows across `>= 10` new competitions for V3 prospective checks) with pre-registered MAE/RMSE/coverage bounds and no material cohort regression.
2. **Quarantine until qualified:** Until a candidate passes every gate and platform qualification (including Windows CNG identity for Windows production), **V2 remains the sole globally promoted production baseline**. V3 is available only via explicit competition-root opt-in on Linux, and `tools/accuracy-preview` remains an isolated read-only diagnostic package with no mark-issuing authority.
3. **LLM non-promotion & no silent fallback:** Numeric LLMs require blind multi-family quorum, invariance checks, and accuracy superiority over matched V2/V3 on identical rows (never available-subset-only cherry-picking). A failed or unavailable selected engine must never silently fall back to another engine.

## Consequences

- **Honest V3 ensemble holdout:** On 278 2025+ rows (20 competition groups), paired whole-tournament bootstrap (`10,000` resamples) estimated V3 `rc5` vs. matched chronological V2 at `-0.68 s` MAE with 95% CI **`[-5.25 s, +3.17 s]`** — crossing zero. The later `accuracy-preview` calibration candidate improved historical MAE by `2.81%` (`23.12 s -> 22.47 s`), missing the `5%` gate. Neither is promoted to default authority.
- **Honest LLM council refusal:** Across three local-council pilots (Qwen3.5 9B, Ministral-3 8B, Gemma3 4B), the final schema-validated conversion pilot reached **`0 / 28`** rows at two-member numeric quorum (`25` Ministral commits, `59` valid abstentions). Numeric LLM authority remains refused; V2 LLMs remain strictly narrative-only.
- **Operational clarity:** Competition operators get deterministic, auditable V2 predictions by default while retaining full signed evidence of every non-promoted experiment in [`ACCURACY_AND_COUNCIL.md`](../ACCURACY_AND_COUNCIL.md).
