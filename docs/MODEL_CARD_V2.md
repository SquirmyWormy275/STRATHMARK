# Model Card: STRATHMARK Prediction Engine V2

- **Model artifact:** [`strathmark/models/prediction_v2_core.json`](../strathmark/models/prediction_v2_core.json) (`prediction-v2-core-20260207`, `4,213` bytes, SHA-256 `6971eb6e...5dd12`)
- **Contract / engine version:** `2.0.0` (`prediction-v2-core-fixed-20260811`, schema v2)
- **Status:** **Established production baseline** (Linux & Windows, Python 3.10–3.13; core NumPy + Pandas only)
- **Authoritative spec & report:** [`PREDICTION_ENGINE_V2.md`](PREDICTION_ENGINE_V2.md) · [`prediction_v2_report.md`](../benchmarks/prediction_v2_report.md) · [`prediction_v2_report.json`](../benchmarks/prediction_v2_report.json)

## 1. Model Summary, Intended Use & Out-of-Scope Boundaries

Prediction Engine V2 is a deterministic two-stage hierarchical log-time model with chronological split-conformal 90% forecast intervals. Given a competitor's strictly prior cutting history, target event (`SB` Standing Block or `UH` Underhand), log diameter, species physical properties (6 timber mechanics features), and gender, it predicts a positive-support lognormal finish-time distribution consumed by the joint Common-Random-Numbers (CRN) handicap mark optimizer.

- **Intended use:** Offline race-day and pre-event woodchopping handicapping (via `HandicapCalculator`, STRATHEX, and the authenticated V2 REST/shadow API) where reproducibility, causal leakage prevention, and calibrated uncertainty are mandatory.
- **Explicitly out of scope:** Predicting non-`SB`/`UH` disciplines, inferring DNF/penalty/wood-moisture/fatigue effects from free-text notes (unverified factors are explicit numeric no-ops), extrapolating far outside observed diameter support (`SB` 228–355 mm, `UH` 254–355 mm), or substituting LLM text output for numeric predictions or start marks (LLMs are narrative-only in V2).

## 2. Causal Data & Evaluation Design

Every training and inference boundary enforces one exclusive UTC cutoff (`result_date < prediction_as_of`). Same-day, future, invalid-date, and undated rows are excluded; competitor identities are anonymized stable IDs.

- **Dataset split (1,311 legacy rows; 1,291 dated admitted, 20 undated excluded):**
  - `fit`: **782** rows | `selection`: **231** rows | `calibration`: **150** rows (`<= 2025-05-31`, `prediction-v2-calibration-2025h1`) | `locked_test`: **128** rows (`2025-07-01` through `2026-02-06`, cutoff `2026-02-07`).
- **Freeze discipline:** Model form, hyperparameters, and split-conformal radii were frozen prior to opening the 128-row locked future window once. Promotion required `>= 1.0%` relative MAE improvement over the strict prior-only incumbent, `<= +0.5%` RMSE worsening, and `>= 100` common rows.

## 3. Case Study: Resolving Simpson's Paradox & Conformal Inversion

A single-stage pooled Huber-Ridge regression on log finish time suffered severe **Simpson's paradox**: elite competitors are assigned larger competition blocks, while novices cut smaller blocks. Pooling across competitors confounded skill with diameter, yielding an unphysical **negative** Standing Block diameter elasticity (`-0.0295`) and near-zero Underhand slope (`+0.0351`). Separately, raw split-conformal fallback caused **conformal radius inversion** on Underhand (`UH`), where deep histories (`4+`, n=68, radius `0.7942`) received a larger multiplier than sparser bands (`0`, `1-3`) falling back to event radius (`0.7573`).

**Resolution** (see [ADR-001](adr/001-within-competitor-fixed-effects-for-diameter.md)):
1. **Stage 1 (within-competitor fixed effects):** Demean log finish times, log diameter, and all 6 wood properties + `species_missing` within each `(competitor_id, event)` group and fit Huber-IRLS ridge (`lambda = 0.10` on diameter, `10.0` on wood controls). Jointly controlling for within-competitor wood properties prevents timber-species differences across shows from biasing the diameter elasticity.
2. **Stage 2 (population intercepts & covariates):** Fit event intercepts, wood properties, and event-by-gender contrasts via Huber-IRLS ridge (`lambda = 10.0`) on diameter-adjusted log times.
3. **Monotonic conformal radii:** `ChronologicalCalibrator.radius()` enforces `radius(event, "0") >= radius(event, "1-3") >= radius(event, "4+")` by taking the maximum over the target band and all deeper calibrated bands (`UH` resolves to `>= 0.7862`; `SB` uses `0.7562` global fallback).

| Metric | Pre-Fix Pooled (`f0550d0`) | Stage 1 Only (`3338643`) | **Production V2 (`a9e862f`)** | Strict Incumbent |
| --- | ---: | ---: | ---: | ---: |
| `log_diameter_SB` slope | `-0.0295` *(inverted)* | `+1.9025` | **`+1.6963`** | n/a |
| `log_diameter_UH` slope | `+0.0351` *(confounded)* | `+2.1368` | **`+2.2042`** | n/a |
| Selection MAE (`n=231`) | `25.58 s` | `24.45 s` | **`24.60 s`** | `28.34 s` |
| Locked MAE (`n=128`) | `16.13 s` | `16.41 s` | **`16.40 s`** (`+20.06%`) | `20.52 s` |
| Locked RMSE (`n=128`) | `33.69 s` | `35.08 s` | **`35.10 s`** (`-21.09%`) | `44.48 s` |
| Locked Median AE (`n=128`) | `4.74 s` | `4.58 s` | **`4.55 s`** | `7.24 s` |
| Locked 90% Coverage / Width | `94.5%` / `80.41 s` | `96.1%` / `81.96 s` | **`95.3%`** / `80.31 s` | n/a |
| Conformal monotonicity | Violated (`UH`) | Enforced | **Enforced (`0 >= 1-3 >= 4+`)** | n/a |

*Note:* The slight locked-MAE trade-off (`16.13 s -> 16.40 s`, while Median AE improved `4.74 s -> 4.55 s` and Selection MAE improved `25.58 s -> 24.60 s`) reflects removing a spurious skill-diameter correlation that could not hold under novel block assignments.

## 4. Locked-Test Slice Performance (`n=128`)

| Cohort Slice | `n` | Claim-Eligible (`>=30`) | V2 MAE | Incumbent MAE | V2 Median AE | V2 90% Coverage | Mean Width |
| --- | ---: | :---: | ---: | ---: | ---: | ---: | ---: |
| **Global** | **128** | **Yes** | **16.40 s** | **20.52 s** | **4.55 s** | **95.3%** | **80.31 s** |
| Event: `SB` | 56 | Yes | 18.08 s | 20.68 s | 3.93 s | 92.9% | 75.43 s |
| Event: `UH` | 72 | Yes | 15.10 s | 20.39 s | 6.73 s | 97.2% | 84.12 s |
| History depth `0` | 5 | No | 33.54 s | 72.40 s | 4.77 s | 100.0% | 122.14 s |
| History depth `1-3` | 27 | No | 11.37 s | 23.07 s | 4.53 s | 100.0% | 77.97 s |
| History depth `4+` | 96 | Yes | 16.92 s | 17.10 s | 4.55 s | 93.8% | 78.80 s |

## 5. Honest Limitations & Non-Promoted Successors

- **Species collinearity:** Only **8** timber species (`S01, S03–S06, S08–S10`) span the 6 physical mechanics covariates; ridge regularization (`lambda = 10.0`) stabilizes predictions, but individual timber-property coefficients are not causally identifiable in isolation.
- **Wide cold-start intervals:** Competitors with zero prior history (`depth 0`) receive broad conditional priors (locked mean width `122.14 s`, `n=5`; selection `111.91 s`, `n=33`) until empirical starts accumulate.
- **Heavy tail outliers:** Locked RMSE (`35.10 s`) vs. Median AE (`4.55 s`) reflects rare extreme cuts (e.g., knotty/defective blocks or unreported equipment slips) that no pre-race covariate observes.
- **Non-promotion of experimental successors** (see [ADR-002](adr/002-causal-promotion-gates-and-v3-quarantine.md) and [`ACCURACY_AND_COUNCIL.md`](ACCURACY_AND_COUNCIL.md)):
  - **V2 optional CatBoost residual learner:** Inactive — no candidate was frozen before the locked test.
  - **V3 adaptive ensemble (`3.0.0rc14`):** Paired whole-tournament bootstrap (`10,000` resamples, 278 2025+ rows) vs. matched chronological V2 estimated `-0.68 s` MAE delta with 95% CI **`[-5.25 s, +3.17 s]`** (crosses zero). The separate `accuracy-preview` calibration candidate improved historical MAE by `2.81%` (`23.12 s -> 22.47 s`), missing the `5%` gate — **not promoted**.
  - **Local 3-family LLM council:** Final conversion pilot validated all 84 responses (`25` Ministral commits, `59` abstentions), achieving **`0 / 28`** rows at two-member numeric quorum — **refused numeric promotion**.

## 6. Reproducible Verification Commands

```bash
python scripts/validate_v2.py --verify-release   # Verify workbook/report/artifact checksums & release gates
python scripts/verify_v2_golden.py               # Verify deterministic public predictions, intervals & marks
pytest tests/test_prediction_v2.py               # Run unit, causal-boundary, Simpson's-paradox & conformal tests
```
