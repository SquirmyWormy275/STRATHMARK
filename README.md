# STRATHMARK

**STRATHMARK** is an offline-capable statistical and machine learning handicapping engine for competitive woodchopping (timbersports). Given historical cutting times, log species properties, and block diameters, it predicts raw cutting-time distributions and computes fair integer handicap start marks so competitors of different skill levels finish together.

## Ecosystem

STRATHMARK is the core prediction and optimization library powering a family of woodchopping competition tools:

```mermaid
flowchart LR
    ORIGIN["BMIS-365-Fall-2025-Project<br/>(Archived Fall 2025 Academic Origin)"] -.->|"evolved into"| CORE
    CORE["STRATHMARK<br/>(Core Prediction & Mark Engine)"] -->|"Python library & offline API"| STRATHEX["STRATHEX<br/>(Offline Judge CLI)"]
    CORE -->|"REST / shadow API"| MISSOULA["Missoula-Pro-Am-Manager<br/>(Flask + PostgreSQL Tournament Web App)"]
```

- **STRATHMARK** (this repository): deterministic hierarchical statistical core (V2), Monte Carlo mark optimizer, FastAPI service, and experimental adaptive-ensemble release candidate (V3).
- **[STRATHEX](https://github.com/SquirmyWormy275/STRATHEX)**: the offline desktop/CLI application judges use on race day to assemble heats, review start marks, and record official results.
- **Missoula-Pro-Am-Manager**: Flask/PostgreSQL tournament operations web application consuming STRATHMARK handicapping services.
- **BMIS-365-Fall-2025-Project**: archived Fall 2025 academic prototype where the project originated.

## Quickstart

Requires Python 3.10–3.13 (Python 3.13 recommended):

```bash
python -m pip install -e ".[dev]"
strathmark demo
pytest tests --ignore=tests/v3
```

`strathmark demo` runs a self-contained synthetic V2 calculation completely offline without touching any competition database. Run `strathmark --help` to inspect the CLI commands (`demo`, `evaluate`, and managed `events` operations).

## V2 Production Core vs. V3 Experimental Candidate

STRATHMARK enforces strict causal evaluation (exclusive UTC cutoffs, frozen pre-lock calibration, and locked future test windows) and deliberately keeps experimental models out of production unless they clear pre-registered promotion gates.

| Dimension | V2 Production Core (`2.0.0` contract) | V3 Experimental Candidate (`3.0.0rc14`) |
| --- | --- | --- |
| **Operational status** | **Established production baseline** (Linux & Windows, Python 3.10–3.13) | **Not globally promoted**; Linux competition profile available by explicit opt-in; Windows rehearsal only (Windows CNG qualification incomplete) |
| **Model architecture** | Two-stage within-competitor Huber-Ridge log-time model + hierarchical competitor state + chronological split-conformal intervals | Multi-assessor Formula + CatBoost multi-quantile hierarchy + linear pool + joint CRN mark optimizer |
| **Causal & statistical hygiene** | Within-competitor fixed effects (jointly controlling for wood properties) eliminate Simpson's paradox diameter confounding (`log_diameter_SB = +1.70`, `log_diameter_UH = +2.20`); monotonic conformal radii enforce `radius(0) >= radius(1-3) >= radius(4+)` | Strict chronological tournament-grouped splits; stationary calendar-day history features (`history_span_days`, `recent_interval_days`, `history_log_trend`) with zero DB-sequence ID leakage |
| **LLM role** | Narrative-only (never touches numeric predictions or marks) | Local LLM council remains **unpromoted / unavailable** in competition profiles because pilot quorum and accuracy gates were not met |
| **Locked out-of-time performance** | **16.40 s MAE / 35.10 s RMSE** (4.55 s median error, 95.3% 90%-interval coverage) vs. 20.52 s MAE / 44.48 s RMSE strict incumbent (**+20.1% MAE improvement**, [model card](docs/MODEL_CARD_V2.md), [validation report](benchmarks/prediction_v2_report.md)) | Separate [Accuracy Preview](tools/accuracy-preview/README.md) calibration candidate improved historical MAE by 2.81% (23.12 s to 22.47 s on 278 examined rows), missing the 5% qualification gate — **not enabled in competition predictions** |
| **Runtime dependencies** | Core NumPy + Pandas only; checksummed JSON artifact (`strathmark/models/prediction_v2_core.json`) | Designated Python 3.13 lockfile + optional CatBoost & `cryptography` extras |

## Understanding Handicap Marks

A smaller mark starts earlier; a faster expected competitor receives a larger mark and waits longer. Every field is rebased so the slowest expected competitor starts on **Mark 3** (the standard count), and marks are optimized jointly across the complete field rather than copied between heats and finals. See [How handicaps work](docs/wiki/Handicap-Mark-Math.md) for worked examples.

## Installation & Usage

Install from PyPI or source:

```bash
python -m pip install "strathmark==3.0.0rc14"
python -c "import strathmark; print(strathmark.__version__)"
```

Optional extras:

- `strathmark[api]`: FastAPI / Uvicorn HTTP service and authenticated shadow endpoints.
- `strathmark[ml]`: Optional CatBoost / XGBoost / LightGBM / scikit-learn estimators.
- `strathmark[llm]`: Optional Ollama + `google-genai` narrative fairness commentary.
- `strathmark[workspace]`: Optional Flask managed-event workspace UI.

For judge-facing operations, see [STRATHEX](https://github.com/SquirmyWormy275/STRATHEX), [Managed event operations](docs/MANAGED_EVENTS.md), and the [Linux V3 competition setup guide](docs/V3_LINUX_COMPETITION.md).

## Documentation

- [V2 Model Card](docs/MODEL_CARD_V2.md) and Architecture Decision Records: [ADR-001 (Within-Competitor Fixed Effects)](docs/adr/001-within-competitor-fixed-effects-for-diameter.md), [ADR-002 (Causal Promotion Gates & V3 Quarantine)](docs/adr/002-causal-promotion-gates-and-v3-quarantine.md)
- [Quick Start](docs/wiki/Quick-Start.md) and [Installation](docs/wiki/Installation.md)
- [Prediction Engine V2 Specification](docs/PREDICTION_ENGINE_V2.md) and [Locked Validation Report](benchmarks/prediction_v2_report.md)
- [Prediction Engine V3 Architecture](docs/PREDICTION_ENGINE_V3.md) and [Engine Selection Policy](docs/wiki/Competition-Engine-Selection.md)
- [Deployment](docs/DEPLOYMENT.md), [Security Hardening](docs/SECURITY_HARDENING.md), [Authority Trust](docs/AUTHORITY_TRUST.md), and [Package Release Policy](docs/PACKAGE_RELEASE.md)
- [Onboarding & Test Isolation](ONBOARDING.md) and [Changelog](CHANGELOG.md)

Licensed under the [Apache 2.0 License](LICENSE).
