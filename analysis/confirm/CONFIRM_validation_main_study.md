**Validation of the Prediction 1 code on the main study (not a confirmation result).** plan-confirm-v1, scripts/confirm/analyze_confirm.py on the existing qwen25 -> qwen3 records (D, F1, F2; F2 of qwen25 = its D records).

| Pair | Status | Suite | D: diff / label | F1: diff / label | F2: diff / label | Pattern | Newer model D cut-off rate | Failing D trials cut off |
|---|---|---|---|---|---|---|---|---|
| qwen25->qwen3 | run | synthetic | -0.112 / harmful | +0.039 / neutral | +0.084 / beneficial | yes | 19.5% | 365 / 400 (91%) |
| qwen25->qwen3 | run | bfcl_simple | -0.354 / harmful | +0.013 / neutral | +0.071 / beneficial | yes | 45.9% | 888 / 960 (92%) |
| qwen25->qwen3 | run | bfcl_multiple | -0.480 / harmful | -0.019 / neutral | +0.054 / beneficial | yes | 56.5% | 1105 / 1171 (94%) |
| **qwen25->qwen3** | | | | | | **3 of 3 suites; shows the pattern: yes** | | |
