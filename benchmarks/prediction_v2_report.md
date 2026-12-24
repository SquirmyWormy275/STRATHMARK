# Prediction Engine V2 Locked Validation

Core release gate: **PASSED**

The workbook checksum was verified before evaluation. Selection and calibration were frozen before the locked 2025-07-01 through 2026-02-06 role was scored.

| Metric | V2 core | Strict incumbent |
| --- | ---: | ---: |
| Rows | 128 | 128 |
| MAE (seconds) | 16.4008 | 20.5172 |
| RMSE (seconds) | 35.0981 | 44.4791 |
| Median absolute error (seconds) | 4.5540 | 7.2358 |
| 90% interval coverage | 0.953 | n/a |
| Mean interval width (seconds) | 80.3141 | n/a |

MAE relative improvement: 20.063%.
RMSE relative worsening: -21.091%.

The optional residual learner is inactive because no candidate was frozen before the locked test. Cohort measurements and minimum-sample labels are retained in the JSON report.
