# Confirmation round (plan-confirm-v1)

Kept separate from the main study's P1-P7 and S1-S9.

## Prediction 1 (confirmatory): thinking pairs

| Pair | Status | Suite | D: diff / label | F1: diff / label | F2: diff / label | Pattern | Newer model D cut-off rate | Failing D trials cut off |
|---|---|---|---|---|---|---|---|---|
| minicpm4-8b->minicpm4.1-8b | run | synthetic | -0.161 / harmful | -0.001 / neutral | +0.081 / beneficial | yes | 31.6% | 565 / 642 (88%) |
| minicpm4-8b->minicpm4.1-8b | run | bfcl_simple | -0.300 / harmful | -0.004 / neutral | +0.096 / beneficial | yes | 51.3% | 945 / 1014 (93%) |
| minicpm4-8b->minicpm4.1-8b | run | bfcl_multiple | -0.283 / harmful | -0.010 / neutral | +0.123 / beneficial | yes | 51.4% | 943 / 1090 (87%) |
| **minicpm4-8b->minicpm4.1-8b** | | | | | | **3 of 3 suites; shows the pattern: yes** | | |
| qwen2.5-3b->qwen3-4b | run | synthetic | -0.074 / harmful | +0.055 / beneficial | +0.140 / beneficial | yes | 21.4% | 389 / 633 (61%) |
| qwen2.5-3b->qwen3-4b | run | bfcl_simple | -0.246 / harmful | +0.023 / neutral | +0.125 / beneficial | yes | 42.2% | 799 / 977 (82%) |
| qwen2.5-3b->qwen3-4b | run | bfcl_multiple | -0.322 / harmful | +0.046 / neutral | +0.135 / beneficial | yes | 51.5% | 1002 / 1199 (84%) |
| **qwen2.5-3b->qwen3-4b** | | | | | | **3 of 3 suites; shows the pattern: yes** | | |
| smollm2-1.7b->smollm3-3b | run | synthetic | -0.122 / harmful | +0.298 / beneficial | +0.233 / beneficial | yes | 71.5% | 1086 / 1146 (95%) |
| smollm2-1.7b->smollm3-3b | run | bfcl_simple | -0.265 / harmful | +0.277 / beneficial | +0.289 / beneficial | yes | 85.0% | 1563 / 1611 (97%) |
| smollm2-1.7b->smollm3-3b | run | bfcl_multiple | -0.234 / harmful | +0.276 / beneficial | +0.332 / beneficial | yes | 85.5% | 1623 / 1659 (98%) |
| **smollm2-1.7b->smollm3-3b** | | | | | | **3 of 3 suites; shows the pattern: yes** | | |
| qwen2.5-1.5b->qwen3-1.7b | run | synthetic | -0.019 / neutral | +0.007 / neutral | -0.054 / harmful | no | 5.9% | 114 / 335 (34%) |
| qwen2.5-1.5b->qwen3-1.7b | run | bfcl_simple | +0.006 / neutral | +0.033 / neutral | +0.024 / neutral | no | 7.7% | 143 / 384 (37%) |
| qwen2.5-1.5b->qwen3-1.7b | run | bfcl_multiple | -0.014 / neutral | +0.024 / neutral | -0.002 / neutral | no | 9.4% | 183 / 441 (41%) |
| **qwen2.5-1.5b->qwen3-1.7b** | | | | | | **0 of 3 suites; shows the pattern: no** | | |

**3 of 4 thinking pairs show the pattern -> supported.** Not run: none.

**Family-level:** Qwen pairs 1 of 2 (qwen2.5-3b->qwen3-4b: yes, qwen2.5-1.5b->qwen3-1.7b: no); non-Qwen pairs 2 of 2 (smollm2-1.7b->smollm3-3b: yes, minicpm4-8b->minicpm4.1-8b: yes) -> **the pattern holds across all tested families**. Not-run pairs count as not showing.

## Prediction 2 (estimation only): non-thinking pairs, F1 flip rate minus rerun flip rate

- round: excess +0.0 pts (F1 flips 0.0%, rerun flips 0.0%), 95% CI +0.0 to +0.0 pts; 15 decisions, 5 pairs
- main_study: excess -7.4 pts (F1 flips 0.0%, rerun flips 7.4%), 95% CI -18.5 to +0.0 pts; 27 decisions, 9 pairs
- pooled: excess -4.8 pts (F1 flips 0.0%, rerun flips 4.8%), 95% CI -11.9 to +0.0 pts; 42 decisions, 14 pairs
- Not run: none
