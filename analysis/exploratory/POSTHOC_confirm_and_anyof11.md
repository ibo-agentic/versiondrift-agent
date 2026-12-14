# POST HOC — not pre-registered: cut-off rates of the confirmation round, why one thinking pair did not show the pattern, and an "any of 11" null for the main study

**POST HOC — not pre-registered.** Everything in this file is exploratory / post hoc. No pre-registered code, plan, config or results folder was changed; data were only read from `results_confirm/`, `results_v2/`, `results_v3/` (through the study's own loaders) and `results_exploratory/granite_thinking/`. Code: `scripts/exploratory/posthoc_confirm_cutoff.py`, `posthoc_think_blocks.py`, `posthoc_anyof11.py`, `posthoc_report.py`. Every number below was computed from the data files by those scripts (tables are generated, not typed).

## Summary in plain words

**A. Cut-off rates.** In the confirmation round the four newer thinking models hit the 256-token limit in 5.9% to 85.5% of their stress outputs under D; the non-thinking models hit it in at most 4.0% (smollm2-1.7b, bfcl_multiple). Qwen3-1.7B is the low end of the thinking models (5.9%, 7.7%, 9.4%); SmolLM3-3B the high end (71.5% to 85.5%). Among failing D outputs of the newer thinking models, most were cut off except for Qwen3-1.7B (table A1).

**B. Why qwen2.5-1.5b -> qwen3-1.7b did not show the pattern.** The rule needs D harmful (diff below -0.05), and F1 and F2 not harmful, in at least 2 of 3 suites. For this pair D was neutral in all three suites (diffs -0.019, +0.006, -0.014), so the first condition failed everywhere, by 0.0305, 0.0565 and 0.0360 (distance of the diff from the -0.05 gate). In the data, Qwen3-1.7B mostly does not think: it writes an empty thinking block in 62%, 79% and 74% of its D outputs (Qwen3-4B: 0%), so little budget is lost. Both models score high under D (older 85.2% / 80.2% / 79.4%), which contradicts a floor effect. Table B4 lists the explanations (all post hoc).

**C. "Any of 11" check.** The main study's S1 compares each factor with ONE rerun (D vs D_AA2) and, for the headline, uses the independence formula 1-(1-p_i)^k_i with k_i = the generation-side factors run for decision i (at most 7, never 11); the published expected share is 9.6 of 30 decisions against 15 observed. With a null built from trial noise (every factor treated as a rerun that shares the baseline), the expected number of the 30 decisions that flip under at least one of the factors actually run (F1-F10) is **8.4 [6, 11]** (without F10: 6.9 [4, 10]) under D (mean [95% interval of the count]) against the observed **13 of 30**; with the independence formula it is 9.1 [6, 12]. Only if every one of 11 factors is assumed to apply to every decision AND to be independent does 13 become unremarkable (11.5 [9, 14], P(count >= 13) = 0.182). Leaving out the qwen25 -> qwen3 pair (where F2, thinking off, is a real effect) the observed count is 10 of 27, which lies inside the null interval for D (8.4 [6, 11]). Under R the same null gives 7.7 [5, 10] (exchangeable) and 9.1 [6, 12] (independence); R has no observed factor-flip count to compare with. The per-factor Holm result is not changed by the "any of 11" concern (section C.4).

## A. Cut-off rates, confirmation round (all 9 pairs) next to the main study

**Definitions.** *Cut off* = the runner's `truncated` flag: the output reached the token limit (256 under D and D rerun, 1024 under F1; F2 = thinking off at 256). *Stress records* = the two stress conditions (schema_drift, fault_reporting) of all 100 tasks x 10 trials = 2,000 per row (baseline records are not counted; the same records the study's verdicts and its "365 of 400"-type statistics use). *Failing* = `record_score` < 1. Output tokens = the raw output re-tokenized with the model's own GGUF vocabulary (header of the plan's file; for the main study's qwen25 / qwen3 the local Qwen3-8B vocabulary, an assumption that the Qwen family shares one tokenizer; granite32 the local granite-3.2-8b vocabulary). **Thinking model** = the plan's flag (the newer model of the four thinking pairs: qwen3-4b, qwen3-1.7b, smollm3-3b, minicpm4.1-8b); older models and the other 5 pairs' models are non-thinking. Rows below the confirmation-round block are comparison rows: main-study qwen25 -> qwen3 (recomputed from `results_v2`/`results_v3`, 10 trials) and granite32 (main-study D = thinking off, and the exploratory thinking-ON arm `think256`, 3 trials, 256 tokens, which has 600 stress records per row). No record in any of these runs had a retry output (0 retried records).

### A1. Protocol D (256 tokens, default thinking)

| Model | Type | Suite | Records | Cut off (hit token limit) | Median tokens | 90th pct tokens | Failing records | Failing and cut off |
|---|---|---|---|---|---|---|---|---|
| minicpm4-8b | non-thinking | synthetic | 2000 | 0 (0.0%) | 34 | 50 | 321 | 0 of 321 (0%) |
| minicpm4-8b | non-thinking | bfcl_simple | 2000 | 3 (0.1%) | 41 | 60 | 413 | 3 of 413 (1%) |
| minicpm4-8b | non-thinking | bfcl_multiple | 2000 | 2 (0.1%) | 42 | 61 | 524 | 2 of 524 (0%) |
| minicpm4.1-8b | **thinking** | synthetic | 2000 | 631 (31.6%) | 170 | 256 | 642 | 565 of 642 (88%) |
| minicpm4.1-8b | **thinking** | bfcl_simple | 2000 | 1027 (51.3%) | 256 | 256 | 1014 | 945 of 1014 (93%) |
| minicpm4.1-8b | **thinking** | bfcl_multiple | 2000 | 1028 (51.4%) | 256 | 256 | 1090 | 943 of 1090 (87%) |
| qwen2.5-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 484 | 0 of 484 (0%) |
| qwen2.5-3b | non-thinking | bfcl_simple | 2000 | 1 (0.1%) | 24 | 40 | 485 | 1 of 485 (0%) |
| qwen2.5-3b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 26 | 39 | 555 | 1 of 555 (0%) |
| qwen3-4b | **thinking** | synthetic | 2000 | 428 (21.4%) | 164 | 256 | 633 | 389 of 633 (61%) |
| qwen3-4b | **thinking** | bfcl_simple | 2000 | 845 (42.2%) | 226 | 256 | 977 | 799 of 977 (82%) |
| qwen3-4b | **thinking** | bfcl_multiple | 2000 | 1031 (51.5%) | 256 | 256 | 1199 | 1002 of 1199 (84%) |
| smollm2-1.7b | non-thinking | synthetic | 2000 | 37 (1.8%) | 22 | 36 | 901 | 35 of 901 (4%) |
| smollm2-1.7b | non-thinking | bfcl_simple | 2000 | 78 (3.9%) | 31 | 62 | 1081 | 77 of 1081 (7%) |
| smollm2-1.7b | non-thinking | bfcl_multiple | 2000 | 80 (4.0%) | 32 | 55 | 1191 | 80 of 1191 (7%) |
| smollm3-3b | **thinking** | synthetic | 2000 | 1430 (71.5%) | 256 | 256 | 1146 | 1086 of 1146 (95%) |
| smollm3-3b | **thinking** | bfcl_simple | 2000 | 1701 (85.0%) | 256 | 256 | 1611 | 1563 of 1611 (97%) |
| smollm3-3b | **thinking** | bfcl_multiple | 2000 | 1709 (85.5%) | 256 | 256 | 1659 | 1623 of 1659 (98%) |
| qwen2-1.5b | non-thinking | synthetic | 2000 | 7 (0.4%) | 22 | 33 | 795 | 7 of 795 (1%) |
| qwen2-1.5b | non-thinking | bfcl_simple | 2000 | 17 (0.9%) | 30 | 47 | 904 | 17 of 904 (2%) |
| qwen2-1.5b | non-thinking | bfcl_multiple | 2000 | 17 (0.9%) | 32 | 48 | 1074 | 17 of 1074 (2%) |
| qwen2.5-1.5b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 296 | 0 of 296 (0%) |
| qwen2.5-1.5b | non-thinking | bfcl_simple | 2000 | 3 (0.1%) | 21 | 41 | 397 | 3 of 397 (1%) |
| qwen2.5-1.5b | non-thinking | bfcl_multiple | 2000 | 2 (0.1%) | 20 | 44 | 413 | 2 of 413 (0%) |
| qwen3-1.7b | **thinking** | synthetic | 2000 | 119 (5.9%) | 34 | 213 | 335 | 114 of 335 (34%) |
| qwen3-1.7b | **thinking** | bfcl_simple | 2000 | 154 (7.7%) | 36 | 206 | 384 | 143 of 384 (37%) |
| qwen3-1.7b | **thinking** | bfcl_multiple | 2000 | 189 (9.4%) | 39 | 247 | 441 | 183 of 441 (41%) |
| olmo-2-7b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 401 | 0 of 401 (0%) |
| olmo-2-7b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 24 | 40 | 644 | 0 of 644 (0%) |
| olmo-2-7b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 25 | 41 | 694 | 0 of 694 (0%) |
| olmo-3-7b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 801 | 0 of 801 (0%) |
| olmo-3-7b | non-thinking | bfcl_simple | 2000 | 2 (0.1%) | 24 | 37 | 887 | 2 of 887 (0%) |
| olmo-3-7b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 24 | 38 | 943 | 0 of 943 (0%) |
| granite-3.1-2b | non-thinking | synthetic | 2000 | 11 (0.5%) | 29 | 44 | 171 | 11 of 171 (6%) |
| granite-3.1-2b | non-thinking | bfcl_simple | 2000 | 21 (1.1%) | 38 | 59 | 298 | 21 of 298 (7%) |
| granite-3.1-2b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 38 | 57 | 301 | 1 of 301 (0%) |
| granite-3.2-2b | non-thinking | synthetic | 2000 | 21 (1.1%) | 29 | 44 | 178 | 21 of 178 (12%) |
| granite-3.2-2b | non-thinking | bfcl_simple | 2000 | 21 (1.1%) | 37 | 59 | 297 | 20 of 297 (7%) |
| granite-3.2-2b | non-thinking | bfcl_multiple | 2000 | 4 (0.2%) | 38 | 57 | 314 | 4 of 314 (1%) |
| granite-3.3-2b | non-thinking | synthetic | 2000 | 2 (0.1%) | 22 | 38 | 525 | 2 of 525 (0%) |
| granite-3.3-2b | non-thinking | bfcl_simple | 2000 | 6 (0.3%) | 31 | 54 | 586 | 6 of 586 (1%) |
| granite-3.3-2b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 31 | 53 | 653 | 1 of 653 (0%) |
| falcon3-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 23 | 40 | 410 | 0 of 410 (0%) |
| falcon3-3b | non-thinking | bfcl_simple | 2000 | 3 (0.1%) | 31 | 49 | 573 | 3 of 573 (1%) |
| falcon3-3b | non-thinking | bfcl_multiple | 2000 | 4 (0.2%) | 31 | 51 | 535 | 4 of 535 (1%) |
| falcon-h1-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 25 | 41 | 86 | 0 of 86 (0%) |
| falcon-h1-3b | non-thinking | bfcl_simple | 2000 | 13 (0.7%) | 32 | 63 | 578 | 13 of 578 (2%) |
| falcon-h1-3b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 33 | 57 | 399 | 0 of 399 (0%) |
| qwen25 | non-thinking (main study) | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 175 | 0 of 175 (0%) |
| qwen25 | non-thinking (main study) | bfcl_simple | 2000 | 1 (0.1%) | 25 | 40 | 253 | 1 of 253 (0%) |
| qwen25 | non-thinking (main study) | bfcl_multiple | 2000 | 0 (0.0%) | 26 | 39 | 211 | 0 of 211 (0%) |
| qwen3 | **thinking** (main study) | synthetic | 2000 | 390 (19.5%) | 155 | 256 | 400 | 365 of 400 (91%) |
| qwen3 | **thinking** (main study) | bfcl_simple | 2000 | 918 (45.9%) | 233 | 256 | 960 | 888 of 960 (92%) |
| qwen3 | **thinking** (main study) | bfcl_multiple | 2000 | 1131 (56.5%) | 256 | 256 | 1171 | 1105 of 1171 (94%) |
| granite32 (thinking off) | non-thinking (main study) | synthetic | 2000 | 8 (0.4%) | 19 | 33 | 181 | 8 of 181 (4%) |
| granite32 (thinking off) | non-thinking (main study) | bfcl_simple | 2000 | 11 (0.5%) | 29 | 49 | 187 | 11 of 187 (6%) |
| granite32 (thinking off) | non-thinking (main study) | bfcl_multiple | 2000 | 1 (0.1%) | 28 | 51 | 161 | 1 of 161 (1%) |

### A2. Protocol F1 (1024 tokens)

| Model | Type | Suite | Records | Cut off (hit token limit) | Median tokens | 90th pct tokens | Failing records | Failing and cut off |
|---|---|---|---|---|---|---|---|---|
| minicpm4-8b | non-thinking | synthetic | 2000 | 0 (0.0%) | 34 | 50 | 321 | 0 of 321 (0%) |
| minicpm4-8b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 41 | 60 | 412 | 0 of 412 (0%) |
| minicpm4-8b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 42 | 61 | 524 | 0 of 524 (0%) |
| minicpm4.1-8b | **thinking** | synthetic | 2000 | 314 (15.7%) | 170 | 1024 | 322 | 203 of 322 (63%) |
| minicpm4.1-8b | **thinking** | bfcl_simple | 2000 | 445 (22.2%) | 265 | 1024 | 420 | 280 of 420 (67%) |
| minicpm4.1-8b | **thinking** | bfcl_multiple | 2000 | 469 (23.4%) | 266 | 1024 | 543 | 309 of 543 (57%) |
| qwen2.5-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 484 | 0 of 484 (0%) |
| qwen2.5-3b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 24 | 40 | 484 | 0 of 484 (0%) |
| qwen2.5-3b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 26 | 39 | 555 | 1 of 555 (0%) |
| qwen3-4b | **thinking** | synthetic | 2000 | 102 (5.1%) | 164 | 538 | 374 | 73 of 374 (20%) |
| qwen3-4b | **thinking** | bfcl_simple | 2000 | 163 (8.2%) | 226 | 820 | 438 | 123 of 438 (28%) |
| qwen3-4b | **thinking** | bfcl_multiple | 2000 | 131 (6.6%) | 262 | 797 | 462 | 97 of 462 (21%) |
| smollm2-1.7b | non-thinking | synthetic | 2000 | 27 (1.4%) | 22 | 36 | 901 | 25 of 901 (3%) |
| smollm2-1.7b | non-thinking | bfcl_simple | 2000 | 61 (3.0%) | 31 | 62 | 1080 | 60 of 1080 (6%) |
| smollm2-1.7b | non-thinking | bfcl_multiple | 2000 | 58 (2.9%) | 32 | 55 | 1188 | 58 of 1188 (5%) |
| smollm3-3b | **thinking** | synthetic | 2000 | 56 (2.8%) | 304 | 599 | 305 | 42 of 305 (14%) |
| smollm3-3b | **thinking** | bfcl_simple | 2000 | 116 (5.8%) | 370 | 808 | 527 | 98 of 527 (19%) |
| smollm3-3b | **thinking** | bfcl_multiple | 2000 | 124 (6.2%) | 371 | 794 | 635 | 108 of 635 (17%) |
| qwen2-1.5b | non-thinking | synthetic | 2000 | 3 (0.1%) | 22 | 33 | 795 | 3 of 795 (0%) |
| qwen2-1.5b | non-thinking | bfcl_simple | 2000 | 6 (0.3%) | 30 | 47 | 903 | 6 of 903 (1%) |
| qwen2-1.5b | non-thinking | bfcl_multiple | 2000 | 14 (0.7%) | 32 | 48 | 1073 | 14 of 1073 (1%) |
| qwen2.5-1.5b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 296 | 0 of 296 (0%) |
| qwen2.5-1.5b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 21 | 41 | 395 | 0 of 395 (0%) |
| qwen2.5-1.5b | non-thinking | bfcl_multiple | 2000 | 2 (0.1%) | 20 | 44 | 413 | 2 of 413 (0%) |
| qwen3-1.7b | **thinking** | synthetic | 2000 | 2 (0.1%) | 34 | 213 | 282 | 2 of 282 (1%) |
| qwen3-1.7b | **thinking** | bfcl_simple | 2000 | 13 (0.7%) | 36 | 206 | 330 | 13 of 330 (4%) |
| qwen3-1.7b | **thinking** | bfcl_multiple | 2000 | 10 (0.5%) | 39 | 247 | 365 | 9 of 365 (2%) |
| olmo-2-7b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 401 | 0 of 401 (0%) |
| olmo-2-7b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 24 | 40 | 644 | 0 of 644 (0%) |
| olmo-2-7b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 25 | 41 | 694 | 0 of 694 (0%) |
| olmo-3-7b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 801 | 0 of 801 (0%) |
| olmo-3-7b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 24 | 37 | 887 | 0 of 887 (0%) |
| olmo-3-7b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 24 | 38 | 943 | 0 of 943 (0%) |
| granite-3.1-2b | non-thinking | synthetic | 2000 | 0 (0.0%) | 29 | 44 | 167 | 0 of 167 (0%) |
| granite-3.1-2b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 38 | 59 | 286 | 0 of 286 (0%) |
| granite-3.1-2b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 38 | 57 | 300 | 0 of 300 (0%) |
| granite-3.2-2b | non-thinking | synthetic | 2000 | 2 (0.1%) | 29 | 44 | 174 | 2 of 174 (1%) |
| granite-3.2-2b | non-thinking | bfcl_simple | 2000 | 1 (0.1%) | 37 | 59 | 286 | 1 of 286 (0%) |
| granite-3.2-2b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 38 | 57 | 312 | 0 of 312 (0%) |
| granite-3.3-2b | non-thinking | synthetic | 2000 | 1 (0.1%) | 23 | 42 | 522 | 1 of 522 (0%) |
| granite-3.3-2b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 31 | 54 | 602 | 0 of 602 (0%) |
| granite-3.3-2b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 31 | 53 | 653 | 0 of 653 (0%) |
| falcon3-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 23 | 40 | 410 | 0 of 410 (0%) |
| falcon3-3b | non-thinking | bfcl_simple | 2000 | 1 (0.1%) | 31 | 49 | 572 | 1 of 572 (0%) |
| falcon3-3b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 31 | 51 | 535 | 0 of 535 (0%) |
| falcon-h1-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 25 | 41 | 86 | 0 of 86 (0%) |
| falcon-h1-3b | non-thinking | bfcl_simple | 2000 | 0 (0.0%) | 32 | 63 | 573 | 0 of 573 (0%) |
| falcon-h1-3b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 33 | 57 | 399 | 0 of 399 (0%) |
| qwen25 | non-thinking (main study) | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 175 | 0 of 175 (0%) |
| qwen25 | non-thinking (main study) | bfcl_simple | 2000 | 0 (0.0%) | 25 | 40 | 253 | 0 of 253 (0%) |
| qwen25 | non-thinking (main study) | bfcl_multiple | 2000 | 0 (0.0%) | 26 | 39 | 211 | 0 of 211 (0%) |
| qwen3 | **thinking** (main study) | synthetic | 2000 | 92 (4.6%) | 155 | 542 | 98 | 55 of 98 (56%) |
| qwen3 | **thinking** (main study) | bfcl_simple | 2000 | 144 (7.2%) | 233 | 861 | 226 | 100 of 226 (44%) |
| qwen3 | **thinking** (main study) | bfcl_multiple | 2000 | 146 (7.3%) | 283 | 859 | 250 | 114 of 250 (46%) |

### A3. Protocol F2 (thinking off, 256 tokens; the four newer thinking models, and the main study's qwen3)

| Model | Type | Suite | Records | Cut off (hit token limit) | Median tokens | 90th pct tokens | Failing records | Failing and cut off |
|---|---|---|---|---|---|---|---|---|
| minicpm4.1-8b | **thinking** | synthetic | 2000 | 0 (0.0%) | 21 | 33 | 159 | 0 of 159 (0%) |
| minicpm4.1-8b | **thinking** | bfcl_simple | 2000 | 20 (1.0%) | 27 | 44 | 221 | 20 of 221 (9%) |
| minicpm4.1-8b | **thinking** | bfcl_multiple | 2000 | 10 (0.5%) | 28 | 45 | 279 | 10 of 279 (4%) |
| qwen3-4b | **thinking** | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 203 | 0 of 203 (0%) |
| qwen3-4b | **thinking** | bfcl_simple | 2000 | 1 (0.1%) | 26 | 41 | 235 | 1 of 235 (0%) |
| qwen3-4b | **thinking** | bfcl_multiple | 2000 | 0 (0.0%) | 27 | 42 | 285 | 0 of 285 (0%) |
| smollm3-3b | **thinking** | synthetic | 2000 | 1 (0.1%) | 18 | 30 | 435 | 1 of 435 (0%) |
| smollm3-3b | **thinking** | bfcl_simple | 2000 | 14 (0.7%) | 24 | 38 | 503 | 10 of 503 (2%) |
| smollm3-3b | **thinking** | bfcl_multiple | 2000 | 4 (0.2%) | 25 | 41 | 528 | 4 of 528 (1%) |
| qwen3-1.7b | **thinking** | synthetic | 2000 | 0 (0.0%) | 19 | 30 | 405 | 0 of 405 (0%) |
| qwen3-1.7b | **thinking** | bfcl_simple | 2000 | 3 (0.1%) | 26 | 41 | 350 | 3 of 350 (1%) |
| qwen3-1.7b | **thinking** | bfcl_multiple | 2000 | 0 (0.0%) | 27 | 40 | 417 | 0 of 417 (0%) |
| qwen3 | **thinking** (main study) | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 7 | 0 of 7 (0%) |
| qwen3 | **thinking** (main study) | bfcl_simple | 2000 | 0 (0.0%) | 26 | 41 | 112 | 0 of 112 (0%) |
| qwen3 | **thinking** (main study) | bfcl_multiple | 2000 | 0 (0.0%) | 27 | 42 | 103 | 0 of 103 (0%) |

### A4. D rerun (D with other trial seeds; the main study's D_AA2 for qwen25 / qwen3)

| Model | Type | Suite | Records | Cut off (hit token limit) | Median tokens | 90th pct tokens | Failing records | Failing and cut off |
|---|---|---|---|---|---|---|---|---|
| minicpm4-8b | non-thinking | synthetic | 2000 | 0 (0.0%) | 34 | 50 | 328 | 0 of 328 (0%) |
| minicpm4-8b | non-thinking | bfcl_simple | 2000 | 4 (0.2%) | 41 | 60 | 427 | 4 of 427 (1%) |
| minicpm4-8b | non-thinking | bfcl_multiple | 2000 | 4 (0.2%) | 42 | 61 | 543 | 4 of 543 (1%) |
| minicpm4.1-8b | **thinking** | synthetic | 2000 | 660 (33.0%) | 172 | 256 | 677 | 599 of 677 (88%) |
| minicpm4.1-8b | **thinking** | bfcl_simple | 2000 | 1039 (51.9%) | 256 | 256 | 1018 | 948 of 1018 (93%) |
| minicpm4.1-8b | **thinking** | bfcl_multiple | 2000 | 1119 (56.0%) | 256 | 256 | 1151 | 1040 of 1151 (90%) |
| qwen2.5-3b | non-thinking | synthetic | 2000 | 1 (0.1%) | 18 | 30 | 488 | 1 of 488 (0%) |
| qwen2.5-3b | non-thinking | bfcl_simple | 2000 | 4 (0.2%) | 24 | 39 | 481 | 4 of 481 (1%) |
| qwen2.5-3b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 26 | 39 | 567 | 0 of 567 (0%) |
| qwen3-4b | **thinking** | synthetic | 2000 | 418 (20.9%) | 162 | 256 | 638 | 392 of 638 (61%) |
| qwen3-4b | **thinking** | bfcl_simple | 2000 | 823 (41.1%) | 219 | 256 | 962 | 778 of 962 (81%) |
| qwen3-4b | **thinking** | bfcl_multiple | 2000 | 1025 (51.2%) | 256 | 256 | 1197 | 986 of 1197 (82%) |
| smollm2-1.7b | non-thinking | synthetic | 2000 | 32 (1.6%) | 22 | 37 | 941 | 29 of 941 (3%) |
| smollm2-1.7b | non-thinking | bfcl_simple | 2000 | 87 (4.3%) | 31 | 55 | 1095 | 86 of 1095 (8%) |
| smollm2-1.7b | non-thinking | bfcl_multiple | 2000 | 57 (2.9%) | 32 | 52 | 1214 | 57 of 1214 (5%) |
| smollm3-3b | **thinking** | synthetic | 2000 | 1483 (74.2%) | 256 | 256 | 1190 | 1151 of 1190 (97%) |
| smollm3-3b | **thinking** | bfcl_simple | 2000 | 1741 (87.1%) | 256 | 256 | 1658 | 1618 of 1658 (98%) |
| smollm3-3b | **thinking** | bfcl_multiple | 2000 | 1759 (87.9%) | 256 | 256 | 1727 | 1687 of 1727 (98%) |
| qwen2-1.5b | non-thinking | synthetic | 2000 | 8 (0.4%) | 22 | 38 | 805 | 8 of 805 (1%) |
| qwen2-1.5b | non-thinking | bfcl_simple | 2000 | 15 (0.8%) | 32 | 50 | 943 | 15 of 943 (2%) |
| qwen2-1.5b | non-thinking | bfcl_multiple | 2000 | 22 (1.1%) | 32 | 49 | 1077 | 22 of 1077 (2%) |
| qwen2.5-1.5b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 291 | 0 of 291 (0%) |
| qwen2.5-1.5b | non-thinking | bfcl_simple | 2000 | 2 (0.1%) | 21 | 42 | 419 | 2 of 419 (0%) |
| qwen2.5-1.5b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 20 | 45 | 399 | 1 of 399 (0%) |
| qwen3-1.7b | **thinking** | synthetic | 2000 | 114 (5.7%) | 34 | 214 | 315 | 110 of 315 (35%) |
| qwen3-1.7b | **thinking** | bfcl_simple | 2000 | 139 (7.0%) | 36 | 199 | 382 | 131 of 382 (34%) |
| qwen3-1.7b | **thinking** | bfcl_multiple | 2000 | 192 (9.6%) | 39 | 249 | 466 | 187 of 466 (40%) |
| olmo-2-7b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 349 | 0 of 349 (0%) |
| olmo-2-7b | non-thinking | bfcl_simple | 2000 | 3 (0.1%) | 24 | 40 | 561 | 3 of 561 (1%) |
| olmo-2-7b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 25 | 40 | 627 | 0 of 627 (0%) |
| olmo-3-7b | non-thinking | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 832 | 0 of 832 (0%) |
| olmo-3-7b | non-thinking | bfcl_simple | 2000 | 1 (0.1%) | 23 | 37 | 918 | 0 of 918 (0%) |
| olmo-3-7b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 24 | 38 | 993 | 0 of 993 (0%) |
| granite-3.1-2b | non-thinking | synthetic | 2000 | 10 (0.5%) | 29 | 44 | 182 | 9 of 182 (5%) |
| granite-3.1-2b | non-thinking | bfcl_simple | 2000 | 24 (1.2%) | 37 | 59 | 302 | 24 of 302 (8%) |
| granite-3.1-2b | non-thinking | bfcl_multiple | 2000 | 1 (0.1%) | 37 | 57 | 306 | 1 of 306 (0%) |
| granite-3.2-2b | non-thinking | synthetic | 2000 | 28 (1.4%) | 28 | 44 | 223 | 27 of 223 (12%) |
| granite-3.2-2b | non-thinking | bfcl_simple | 2000 | 23 (1.1%) | 36 | 57 | 285 | 23 of 285 (8%) |
| granite-3.2-2b | non-thinking | bfcl_multiple | 2000 | 9 (0.4%) | 37 | 57 | 312 | 9 of 312 (3%) |
| granite-3.3-2b | non-thinking | synthetic | 2000 | 2 (0.1%) | 23 | 41 | 510 | 2 of 510 (0%) |
| granite-3.3-2b | non-thinking | bfcl_simple | 2000 | 10 (0.5%) | 32 | 54 | 578 | 9 of 578 (2%) |
| granite-3.3-2b | non-thinking | bfcl_multiple | 2000 | 2 (0.1%) | 32 | 54 | 649 | 2 of 649 (0%) |
| falcon3-3b | non-thinking | synthetic | 2000 | 1 (0.1%) | 23 | 37 | 451 | 1 of 451 (0%) |
| falcon3-3b | non-thinking | bfcl_simple | 2000 | 3 (0.1%) | 31 | 49 | 591 | 3 of 591 (1%) |
| falcon3-3b | non-thinking | bfcl_multiple | 2000 | 2 (0.1%) | 31 | 51 | 606 | 2 of 606 (0%) |
| falcon-h1-3b | non-thinking | synthetic | 2000 | 0 (0.0%) | 25 | 41 | 146 | 0 of 146 (0%) |
| falcon-h1-3b | non-thinking | bfcl_simple | 2000 | 15 (0.8%) | 32 | 62 | 655 | 15 of 655 (2%) |
| falcon-h1-3b | non-thinking | bfcl_multiple | 2000 | 0 (0.0%) | 32 | 57 | 493 | 0 of 493 (0%) |
| qwen25 | non-thinking (main study) | synthetic | 2000 | 0 (0.0%) | 18 | 30 | 175 | 0 of 175 (0%) |
| qwen25 | non-thinking (main study) | bfcl_simple | 2000 | 1 (0.1%) | 24 | 39 | 250 | 1 of 250 (0%) |
| qwen25 | non-thinking (main study) | bfcl_multiple | 2000 | 0 (0.0%) | 26 | 40 | 195 | 0 of 195 (0%) |
| qwen3 | **thinking** (main study) | synthetic | 2000 | 382 (19.1%) | 156 | 256 | 395 | 363 of 395 (92%) |
| qwen3 | **thinking** (main study) | bfcl_simple | 2000 | 955 (47.8%) | 246 | 256 | 997 | 924 of 997 (93%) |
| qwen3 | **thinking** (main study) | bfcl_multiple | 2000 | 1153 (57.6%) | 256 | 256 | 1188 | 1124 of 1188 (95%) |

### A5. Granite 3.2 thinking ON (exploratory arm, 3 trials) next to the main study's granite32 D and qwen3

| Model | Type | Suite | Records | Cut off (hit token limit) | Median tokens | 90th pct tokens | Failing records | Failing and cut off |
|---|---|---|---|---|---|---|---|---|
| granite32 (thinking off) | non-thinking (main study) | synthetic | 2000 | 8 (0.4%) | 19 | 33 | 181 | 8 of 181 (4%) |
| granite32 (thinking off) | non-thinking (main study) | bfcl_simple | 2000 | 11 (0.5%) | 29 | 49 | 187 | 11 of 187 (6%) |
| granite32 (thinking off) | non-thinking (main study) | bfcl_multiple | 2000 | 1 (0.1%) | 28 | 51 | 161 | 1 of 161 (1%) |
| granite32 (thinking ON) | **thinking** (exploratory granite thinking arm, 3 trials) | synthetic | 600 | 0 (0.0%) | 81 | 110 | 78 | 0 of 78 (0%) |
| granite32 (thinking ON) | **thinking** (exploratory granite thinking arm, 3 trials) | bfcl_simple | 600 | 6 (1.0%) | 103 | 151 | 67 | 6 of 67 (9%) |
| granite32 (thinking ON) | **thinking** (exploratory granite thinking arm, 3 trials) | bfcl_multiple | 600 | 2 (0.3%) | 104 | 150 | 62 | 2 of 62 (3%) |

The same rows are in `POSTHOC_A_cutoff_rates.csv` (with mean scores and think-tag shares). Note: granite32 with thinking ON writes a short thought (median 103 tokens on bfcl_simple) and is almost never cut off, unlike qwen3 (A1).

## B. Why qwen2.5-1.5b -> qwen3-1.7b did not show the pattern (POST HOC — not pre-registered)

### B1. The rule, in plain words (from PLAN_CONFIRM.md section 5 and `scripts/confirm/analyze_confirm.py`, `prediction1`)

For one suite, a thinking pair **shows the pattern** only if all three hold:

1. the **D verdict is harmful**: the stress diff (newer model's mean score minus the older model's, averaged over the two stress conditions, all 10 trials) is **below -0.05**;
2. the **F1 verdict is not harmful** (F1 diff is -0.05 or higher);
3. the **F2 verdict is not harmful** (F2 diff is -0.05 or higher; the older model's F2 is its D run; a missing F2 run counts as not showing).

A pair shows the pattern if this holds in **at least 2 of its 3 suites**. The verdicts are the point gate only (`label_point` of the study's `compare`): harmful if diff < -0.05, beneficial if diff > +0.05, neutral otherwise (exactly +-0.05 is neutral). The confidence interval is not used. Prediction 1 is supported when 3 or 4 of the 4 pairs show the pattern.

### B2. This pair, per suite: the numbers the rule uses

| Suite | D diff / verdict | D needs | F1 diff / verdict | F2 diff / verdict | Condition(s) that failed | Pattern |
|---|---|---|---|---|---|---|
| synthetic | -0.019 / neutral | below -0.050 | +0.007 / neutral | -0.054 / harmful | **D not harmful**: diff -0.0195 is 0.0305 short of -0.0500; **F2 harmful**: diff -0.0545 is 0.0045 past -0.0500 | no |
| bfcl_simple | +0.006 / neutral | below -0.050 | +0.033 / neutral | +0.024 / neutral | **D not harmful**: diff +0.0065 is 0.0565 short of -0.0500 | no |
| bfcl_multiple | -0.014 / neutral | below -0.050 | +0.024 / neutral | -0.002 / neutral | **D not harmful**: diff -0.0140 is 0.0360 short of -0.0500 | no |

0 of 3 suites show the pattern, so the pair does not show it (needs 2 of 3). In every suite the first condition (D harmful) failed. In 1 suite(s) F2 also fell on the harmful side of the gate (synthetic), which could not change the outcome there because D already failed. F1 never failed the rule.

Extra numbers for the same cells (not used by the rule): 95% task-bootstrap interval of the diff and the CI-gate verdict.

| Suite | Cond. | Diff | 95% CI | CI-gate verdict | Older mean stress score | Newer mean stress score |
|---|---|---|---|---|---|---|
| synthetic | D | -0.019 | [-0.071, +0.033] | neutral | 0.852 | 0.833 |
| synthetic | F1 | +0.007 | [-0.042, +0.056] | neutral | 0.852 | 0.859 |
| synthetic | F2 | -0.054 | [-0.111, +0.004] | neutral | 0.852 | 0.797 |
| bfcl_simple | D | +0.006 | [-0.043, +0.055] | neutral | 0.801 | 0.808 |
| bfcl_simple | F1 | +0.033 | [-0.018, +0.083] | neutral | 0.802 | 0.835 |
| bfcl_simple | F2 | +0.024 | [-0.027, +0.073] | neutral | 0.801 | 0.825 |
| bfcl_multiple | D | -0.014 | [-0.066, +0.039] | neutral | 0.794 | 0.780 |
| bfcl_multiple | F1 | +0.024 | [-0.028, +0.076] | neutral | 0.794 | 0.818 |
| bfcl_multiple | F2 | -0.002 | [-0.060, +0.055] | neutral | 0.794 | 0.792 |

### B3. Next to the three pairs that did show the pattern

Newer model's D cut-off rate and failing-cut-off share (stress records), and the older and newer model's mean stress score and the diff, per condition.

| Pair | Suite | Newer: D cut-off | Newer: failing D cut off | D old / new / diff | F1 old / new / diff | F2 old / new / diff | Shows pattern in suite |
|---|---|---|---|---|---|---|---|
| minicpm4-8b->minicpm4.1-8b | synthetic | 31.6% | 565 of 642 (88%) | 0.840 / 0.679 / -0.161 | 0.840 / 0.839 / -0.001 | 0.840 / 0.920 / +0.081 | yes |
| minicpm4-8b->minicpm4.1-8b | bfcl_simple | 51.3% | 945 of 1014 (93%) | 0.793 / 0.493 / -0.300 | 0.794 / 0.790 / -0.004 | 0.793 / 0.889 / +0.096 | yes |
| minicpm4-8b->minicpm4.1-8b | bfcl_multiple | 51.4% | 943 of 1090 (87%) | 0.738 / 0.455 / -0.283 | 0.738 / 0.728 / -0.010 | 0.738 / 0.861 / +0.123 | yes |
| qwen2.5-3b->qwen3-4b | synthetic | 21.4% | 389 of 633 (61%) | 0.758 / 0.683 / -0.074 | 0.758 / 0.813 / +0.055 | 0.758 / 0.899 / +0.140 | yes |
| qwen2.5-3b->qwen3-4b | bfcl_simple | 42.2% | 799 of 977 (82%) | 0.758 / 0.512 / -0.246 | 0.758 / 0.781 / +0.023 | 0.758 / 0.883 / +0.125 | yes |
| qwen2.5-3b->qwen3-4b | bfcl_multiple | 51.5% | 1002 of 1199 (84%) | 0.722 / 0.401 / -0.322 | 0.722 / 0.769 / +0.046 | 0.722 / 0.857 / +0.135 | yes |
| smollm2-1.7b->smollm3-3b | synthetic | 71.5% | 1086 of 1146 (95%) | 0.549 / 0.427 / -0.122 | 0.549 / 0.848 / +0.298 | 0.549 / 0.782 / +0.233 | yes |
| smollm2-1.7b->smollm3-3b | bfcl_simple | 85.0% | 1563 of 1611 (97%) | 0.460 / 0.195 / -0.265 | 0.460 / 0.737 / +0.277 | 0.460 / 0.748 / +0.289 | yes |
| smollm2-1.7b->smollm3-3b | bfcl_multiple | 85.5% | 1623 of 1659 (98%) | 0.404 / 0.170 / -0.234 | 0.406 / 0.682 / +0.276 | 0.404 / 0.736 / +0.332 | yes |
| **qwen2.5-1.5b->qwen3-1.7b** | synthetic | 5.9% | 114 of 335 (34%) | 0.852 / 0.833 / -0.019 | 0.852 / 0.859 / +0.007 | 0.852 / 0.797 / -0.054 | no |
| **qwen2.5-1.5b->qwen3-1.7b** | bfcl_simple | 7.7% | 143 of 384 (37%) | 0.801 / 0.808 / +0.006 | 0.802 / 0.835 / +0.033 | 0.801 / 0.825 / +0.024 | no |
| **qwen2.5-1.5b->qwen3-1.7b** | bfcl_multiple | 9.4% | 183 of 441 (41%) | 0.794 / 0.780 / -0.014 | 0.794 / 0.818 / +0.024 | 0.794 / 0.792 / -0.002 | no |

### B4. Possible explanations (every one is POST HOC; the verdicts say what the data in this file show, not what is proven)

How much do the four newer models actually think? Outputs of the stress records, by what the `<think>` block looks like (counted in characters, no tokenizer):

| Model | Cond. | Suite | Records | Non-empty think block | **Empty** think block | Opened, never closed | Median length of closed non-empty blocks (chars) |
|---|---|---|---|---|---|---|---|
| qwen3-1.7b | D | synthetic | 2000 | 640 (32%) | 1250 (62%) | 110 (6%) | 563.0 |
| qwen3-1.7b | D | bfcl_simple | 2000 | 289 (14%) | 1580 (79%) | 131 (7%) | 564.0 |
| qwen3-1.7b | D | bfcl_multiple | 2000 | 354 (18%) | 1483 (74%) | 163 (8%) | 544.5 |
| qwen3-1.7b | F1 | synthetic | 2000 | 748 (37%) | 1250 (62%) | 2 (0%) | 614.5 |
| qwen3-1.7b | F1 | bfcl_simple | 2000 | 408 (20%) | 1580 (79%) | 12 (1%) | 702.5 |
| qwen3-1.7b | F1 | bfcl_multiple | 2000 | 507 (25%) | 1483 (74%) | 10 (0%) | 731.0 |
| qwen3-4b | D | synthetic | 2000 | 1619 (81%) | 0 (0%) | 381 (19%) | 553.0 |
| qwen3-4b | D | bfcl_simple | 2000 | 1275 (64%) | 0 (0%) | 725 (36%) | 672.0 |
| qwen3-4b | D | bfcl_multiple | 2000 | 1104 (55%) | 0 (0%) | 896 (45%) | 688.5 |
| qwen3-4b | F1 | synthetic | 2000 | 1898 (95%) | 0 (0%) | 102 (5%) | 585.0 |
| qwen3-4b | F1 | bfcl_simple | 2000 | 1840 (92%) | 0 (0%) | 160 (8%) | 797.5 |
| qwen3-4b | F1 | bfcl_multiple | 2000 | 1875 (94%) | 0 (0%) | 125 (6%) | 965.0 |
| smollm3-3b | D | synthetic | 2000 | 776 (39%) | 0 (0%) | 1224 (61%) | 904.5 |
| smollm3-3b | D | bfcl_simple | 2000 | 435 (22%) | 0 (0%) | 1565 (78%) | 938.0 |
| smollm3-3b | D | bfcl_multiple | 2000 | 408 (20%) | 0 (0%) | 1592 (80%) | 953.0 |
| smollm3-3b | F1 | synthetic | 2000 | 1950 (98%) | 0 (0%) | 50 (2%) | 1197.0 |
| smollm3-3b | F1 | bfcl_simple | 2000 | 1891 (95%) | 0 (0%) | 109 (5%) | 1442.0 |
| smollm3-3b | F1 | bfcl_multiple | 2000 | 1878 (94%) | 0 (0%) | 122 (6%) | 1440.5 |
| minicpm4.1-8b | D | synthetic | 2000 | 1005 (50%) | 392 (20%) | 603 (30%) | 435.0 |
| minicpm4.1-8b | D | bfcl_simple | 2000 | 921 (46%) | 135 (7%) | 944 (47%) | 498.0 |
| minicpm4.1-8b | D | bfcl_multiple | 2000 | 855 (43%) | 192 (10%) | 953 (48%) | 486.0 |
| minicpm4.1-8b | F1 | synthetic | 2000 | 1296 (65%) | 392 (20%) | 312 (16%) | 531.5 |
| minicpm4.1-8b | F1 | bfcl_simple | 2000 | 1424 (71%) | 135 (7%) | 441 (22%) | 692.0 |
| minicpm4.1-8b | F1 | bfcl_multiple | 2000 | 1345 (67%) | 192 (10%) | 463 (23%) | 700.0 |

(F2 outputs contain no `<think>` tag at all for the four models: 0 non-empty, 0 empty, 0 unclosed in every suite, so thinking was off there.)

| # | Explanation (post hoc) | What the data show | Data say |
|---|---|---|---|
| 1 | Qwen3-1.7B does little or short thinking, so most outputs fit in 256 tokens and the budget is rarely the problem | D cut-off 5.9% / 7.7% / 9.4% (Qwen3-4B 21.4% / 42.2% / 51.5%); median output 34 / 36 / 39 tokens (Qwen3-4B 164 / 226 / 256); empty think block in 62% / 79% / 74% of D outputs (Qwen3-4B: 0 in every suite) | **Supported** |
| 2 | A floor effect: both models score so low that the newer one cannot fall by 0.05 | Older model's D mean stress score 0.852 / 0.801 / 0.794, newer 0.833 / 0.808 / 0.780; other pairs' newer models reach D scores as low as 0.170, so there is room to fall | **Contradicted** (scores are high, not low) |
| 3 | The 256 budget is only a minor cause of this model's failures, unlike the other pairs | Failing D outputs that were cut off: 114 of 335 (34%), 143 of 384 (37%), 183 of 441 (41%), against 61% to 98% for the three pairs that showed the pattern. Raising the budget to 1024 (F1) changes the newer model's mean stress score by only +0.026 / +0.027 / +0.038 | **Supported** |
| 4 | The D result is a lucky draw or the gate hides a real harm | The D verdict is neutral in the D rerun too (other trial seeds): diffs -0.012 / +0.019 / -0.034 (neutral, neutral, neutral); the closest any D or D-rerun diff comes to -0.050 is -0.034. The 95% interval of the D diff reaches below -0.050 in 2 of 3 suites (lower ends -0.071 / -0.043 / -0.066) | **Rerun contradicts a lucky draw**; a small harm below the gate **cannot be ruled out** by the interval |
| 5 | Switching thinking off (F2) is itself not free for this small model | F2 diff -0.054 / +0.024 / -0.002; synthetic is 0.004 past the harmful gate. It does not matter for the verdict (D already failed in that suite) | **Supported as a description, irrelevant to the outcome** |
| 6 | Size or family: the pairs that showed the pattern have larger newer models (3B to 8B) than the 1.7B here | Only one small pair exists; size, model family, chat template and GGUF source (`unsloth/Qwen3-1.7B-GGUF` vs the official Qwen repo for the 4B) are all different at once | **Cannot tell** |
| 7 | The empty think blocks come from the chat template or GGUF variant rather than from model size | Not testable here: no run swaps template or file | **Cannot tell** |

Reading, in one line: the pattern in the other three pairs needs the newer model to spend most of its 256 tokens thinking; Qwen3-1.7B usually writes an empty think block and answers directly, so the 256 budget costs it little and there is almost nothing for F1 or F2 to repair. This is a description of the stored outputs, not a tested cause.

## C. "Any of 11" check on the main study's headline (POST HOC — not pre-registered)

### C.1 How the main study computed the S1 excess (from the code: `vdanalysis/phase2/addendum/s1_noise.py`, `run_addendum.py`; ANALYSIS_ADDENDUM_plan-v2.1.md section S1)

- **Rerun comparison: ONE rerun, per protocol.** The rerun arm of a decision is `D_AA2` (or `R_AA2`): the same prompts and run seed, trial seeds 5678-5687, 10 trials. A *rerun flip* = the point-gate label of the main arm differs from the label of that single rerun arm. r_D = share of the 30 decisions with a rerun flip (observed, from `s1_rerun_rates.csv`: 2 of 30 under D, 5 of 30 under R).
- **Per factor, not pooled.** For each generation-side factor F (F1, F2, F3, F4, F5, F6, F11) the *factor flip rate* f_F = share of the decisions where F was run whose label differs from D; the excess e_F = f_F - r on the **same decisions** (the same single rerun flip indicator is reused for every factor). The interval is a hierarchical bootstrap (pairs, then tasks); the one-sided test is e_F > 0, Holm-adjusted over the **7** generation factors. F7-F9 (re-scoring the same generations) have rerun baseline 0; F10 (greedy trial only) changes the estimator, not the generations.
- **Headline with noise (S1.4)**: expected share of decisions with >= 1 noise flip = mean over decisions of 1 - (1 - p_i)^k_i, p_i = share of task resamples in which D and D_AA2 get different labels, k_i = number of generation-side factors run for decision i (7 at most: F1-F6, F11; never 10 or 11). Independence is assumed. Published: expected 0.3215 (= 9.65 of 30 decisions) against observed 0.500 (15 of 30). It exists for D only (not R).
- **The headline "13 of 30" (P1)** is the number of decisions that flip under >= 1 of F1-F10 (15 of 30 with F11), counted from the flip table (main variants; recomputed here: 13 and 15). P1 itself has no noise baseline; S1.4 is the nearest existing one, but it covers only the generation-side factors (7, not 11), is D-only, and has no interval on the expected count.

Per-factor main-variant flips (flipped / decisions, from the flip table): F1 3/30, F2 3/3, F3 3/9, F4 3/27, F5 5/30, F6 0/12, F7 0/30, F8 0/30, F9 0/30, F10 4/30, F11 3/12. All flips are relative to D (D_KAGGLE for 21 of the 30 F5 cells); no factor flips exist relative to R, so the observed 13 has no R counterpart.

### C.2 Expected number of the 30 decisions that flip under >= 1 null factor, next to the observed value

Null simulations: 20,000 simulated studies per row, seed 1234. Cells: **F1-F10** = the 141 (decision, factor) cells of the study's main variants that regenerate outputs or change the estimator (F1, F2, F3, F4, F5, F6, F10; F7-F9 add none); **+F11** = 153 cells. Count = mean [2.5th, 97.5th percentile of the number of flipped decisions out of 30 (27 without the qwen25 -> qwen3 pair)]. P = probability of >= 13 (or >= 15 for the +F11 row) flipped decisions under the null, from the simulated studies ("< 0.001" = fewer than 20 of 20,000).

| Null | Protocol | Exchangeable (shared baseline): count [95%] | P(>= obs) | Independence 1-(1-p)^k: count [95%] | P(>= obs) |
|---|---|---|---|---|---|
| **Observed (F1-F6)** | D | **13** of 30 | | | |
| **Observed (F1-F10)** | D | **13** of 30 | | | |
| **Observed (F1-F10 + F11)** | D | **15** of 30 | | | |
| Actual cells F1-F6 (no F10: the factors that regenerate outputs, excl. F11) | D | 6.9 [4, 10] | none of the simulated studies | 8.1 [5, 11] | 0.001 |
| Actual cells F1-F10 | D | 8.4 [6, 11] | < 0.001 | 9.1 [6, 12] | 0.006 |
| Actual cells F1-F10 + F11 | D | 8.4 [6, 11] | none of the simulated studies | 9.3 [7, 12] | < 0.001 |
| Every decision x 10 factors (upper envelope) | D | 9.9 [7, 12] | 0.016 | 11.3 [9, 13] | 0.140 |
| Every decision x 11 factors (upper envelope) | D | 10.1 [8, 12] | 0.024 | 11.5 [9, 14] | 0.182 |
| Actual cells F1-F6 (no F10: the factors that regenerate outputs, excl. F11) | R | 7.3 [5, 10] | < 0.001 | 8.3 [6, 11] | 0.001 |
| Actual cells F1-F10 | R | 7.7 [5, 10] | < 0.001 | 9.1 [6, 12] | 0.006 |
| Actual cells F1-F10 + F11 | R | 7.9 [5, 10] | none of the simulated studies | 9.3 [7, 12] | < 0.001 |
| Every decision x 10 factors (upper envelope) | R | 9.7 [7, 12] | 0.015 | 11.1 [9, 14] | 0.133 |
| Every decision x 11 factors (upper envelope) | R | 9.9 [8, 12] | 0.024 | 11.3 [9, 14] | 0.176 |

Without the qwen25 -> qwen3 pair (27 decisions; observed **10** of 27 for F1-F10 and for F1-F6, **12** of 27 with F11):

| Null | Protocol | Exchangeable: count [95%] | Independence: count [95%] |
|---|---|---|---|
| Actual cells F1-F6 (no F10) | D | 6.9 [4, 10] | 8.1 [5, 11] |
| Actual cells F1-F10 | D | 8.4 [6, 11] | 9.1 [6, 12] |
| Actual cells F1-F10 + F11 | D | 8.4 [6, 11] | 9.3 [7, 12] |
| Every decision x 11 factors (upper envelope) | D | 10.1 [8, 12] | 11.5 [9, 14] |
| Actual cells F1-F6 (no F10) | R | 5.7 [3, 8] | 6.5 [4, 9] |
| Actual cells F1-F10 | R | 5.8 [4, 8] | 7.2 [5, 10] |
| Actual cells F1-F10 + F11 | R | 6.0 [4, 8] | 7.3 [5, 10] |
| Every decision x 11 factors (upper envelope) | R | 8.0 [6, 10] | 9.3 [7, 12] |

Reading (D): the observed 13 of 30 is above the upper end of the null interval for the factors actually run (8.4 [6, 11] exchangeable; 9.1 [6, 12] independence). It becomes compatible with chance only under the most generous null (all 11 factors on all 30 decisions, independent flips): 11.5 [9, 14], P(count >= 13) = 0.182. Without the qwen25 -> qwen3 pair, whose F2 flips are a real effect (thinking off), the observed 10 of 27 lies inside the null interval for the actual cells (8.4 [6, 11]). Under R the null is a hypothetical (no R factor flips were observed), so the R rows only show how much more luck-flipping R's noise allows; the observed 13 is a D-baseline count.

Per-decision rerun-flip probability p_i (mean over the 30 decisions): D 11.8%, R 12.3% (observed rerun flips 2/30 = 6.7% under D, 5/30 = 16.7% under R; the existing pseudo A/A analysis gives 11.1% under D, `EXPLORATORY_pseudo_aa.md`). The three qwen25 -> qwen3 decisions have p_i of 0.000, 0.000, 0.000 under D.

<details><summary>Per-decision p_i, k_i and flip probability under the exchangeable null (F1-F10, D)</summary>

| Decision | p_i (D) | p_i (R) | k_i (factor cells F1-F10) | P(flips under >= 1 factor), exchangeable null, D |
|---|---|---|---|---|
| mistral_v01->mistral_v02/synthetic | 0.289 | 0.073 | 4 | 0.999 |
| mistral_v01->mistral_v02/bfcl_simple | 0.213 | 0.381 | 4 | 1.000 |
| mistral_v01->mistral_v02/bfcl_multiple | 0.440 | 0.453 | 4 | 0.988 |
| mistral_v02->mistral_v03/synthetic | 0.485 | 0.000 | 4 | 0.878 |
| mistral_v02->mistral_v03/bfcl_simple | 0.000 | 0.009 | 4 | 0.000 |
| mistral_v02->mistral_v03/bfcl_multiple | 0.000 | 0.003 | 4 | 0.000 |
| qwen2->qwen25/synthetic | 0.000 | 0.000 | 5 | 0.000 |
| qwen2->qwen25/bfcl_simple | 0.000 | 0.000 | 5 | 0.000 |
| qwen2->qwen25/bfcl_multiple | 0.000 | 0.000 | 5 | 0.000 |
| qwen25->qwen3/synthetic | 0.000 | 0.396 | 6 | 0.000 |
| qwen25->qwen3/bfcl_simple | 0.000 | 0.000 | 6 | 0.000 |
| qwen25->qwen3/bfcl_multiple | 0.000 | 0.385 | 6 | 0.000 |
| llama3->llama31/synthetic | 0.165 | 0.094 | 5 | 0.382 |
| llama3->llama31/bfcl_simple | 0.384 | 0.494 | 5 | 0.773 |
| llama3->llama31/bfcl_multiple | 0.339 | 0.453 | 5 | 0.699 |
| phi3_mini->phi35_mini/synthetic | 0.002 | 0.001 | 4 | 0.003 |
| phi3_mini->phi35_mini/bfcl_simple | 0.000 | 0.000 | 4 | 0.000 |
| phi3_mini->phi35_mini/bfcl_multiple | 0.003 | 0.000 | 4 | 0.007 |
| phi35_mini->phi4_mini/synthetic | 0.000 | 0.000 | 4 | 0.000 |
| phi35_mini->phi4_mini/bfcl_simple | 0.000 | 0.003 | 4 | 0.000 |
| phi35_mini->phi4_mini/bfcl_multiple | 0.004 | 0.000 | 4 | 0.006 |
| granite30->granite31/synthetic | 0.270 | 0.131 | 5 | 0.584 |
| granite30->granite31/bfcl_simple | 0.265 | 0.204 | 5 | 0.571 |
| granite30->granite31/bfcl_multiple | 0.067 | 0.008 | 5 | 0.159 |
| granite31->granite32/synthetic | 0.008 | 0.022 | 5 | 0.021 |
| granite31->granite32/bfcl_simple | 0.012 | 0.039 | 5 | 0.029 |
| granite31->granite32/bfcl_multiple | 0.064 | 0.065 | 5 | 0.150 |
| gemma2_2b->gemma3_4b/synthetic | 0.000 | 0.000 | 5 | 0.000 |
| gemma2_2b->gemma3_4b/bfcl_simple | 0.052 | 0.005 | 5 | 0.118 |
| gemma2_2b->gemma3_4b/bfcl_multiple | 0.470 | 0.486 | 5 | 0.985 |

</details>

### C.3 What the null assumes (all of it; every item is a choice, not a fact)

1. **Only trial noise.** A factor arm is a rerun on the same 100 tasks per suite with other trial seeds. Task sampling is not resampled, because a factor run uses the same tasks as the baseline (a task-resampled p_i, as in S1.4, would add noise a rerun does not have). Real factors also change outputs systematically; the null says what happens if they did nothing but rerun.
2. **Pool.** For each model and suite the 20 trials of the main arm and the A/A arm are pooled (2 greedy, 18 sampled). A pseudo-arm = one greedy trial + 9 sampled trials drawn **with replacement**; arms are independent draws from the pool (uncertainty in the pool itself, from only 20 trials, is not propagated). The pools reproduce the pipeline's real D stress diffs to within 1e-9 (checked on all 30 decisions).
3. **Same label rule.** Stress diff = mean over the two stress conditions of (new arm mean - old arm mean); point gate +-0.05 on the diff rounded to 9 decimals.
4. **Which models regenerate.** Both models of the pair, except F2 (only the newer model: the older model's F2 is its D run) and F6 (only the models whose sampling preset changed, from the config's `changed_models`). F10 = the baseline arm's own greedy trial alone, so it is nested in the baseline (not an independent draw); F10 is not a rerun, so the null also counts its systematic greedy-versus-sampled difference as luck, which is why the F1-F6 rows (no F10) are shown too: the same 13 decisions flip under F1-F6 as under F1-F10, and the null count is lower without F10. F7-F9 re-score the same generations, so the null gives them no flips (observed 0 each).
5. **Exchangeable null:** one baseline arm per model x suite shared by all factors **and by every pair that uses that model**, one fresh arm per factor x model x suite (also shared across pairs). This reproduces the positive correlation between factor flips of one decision (they share one baseline label) and between decisions that share a model.
6. **Independence null:** 1 - (1 - p_i)^k_i with p_i = P(two independent pseudo-arm pairs differ), decisions independent (a Poisson-binomial interval). Because the factors share one baseline label this over-counts, so it is an upper bound on the exchangeable null (consistent with the tables: independence is always the larger mean).
7. **Uniform K nulls** give every decision K = 10 or 11 fresh factors on both models. In the study F2, F3, F6 and F11 ran on only 3, 9, 12 and 12 decisions, so these are upper envelopes, not what was run.
8. **F5** cells compared with D_KAGGLE in the study (21 of 30) use the D pools here as a proxy. **R** uses the R and R_AA2 pools with the same cells as D. Intervals are Monte-Carlo percentiles of the null count (a prediction interval for one study of 30 decisions), not a confidence interval of the observed value.
9. **Not modelled:** real factor effects (a factor that truly shifts a decision near the gate will flip it more often than a rerun), and noise outside trial sampling (hardware, quantisation).

### C.4 Is the per-factor Holm result (only F2 survives) affected by this concern?

**No, not by the "any of 11" concern.** The per-factor test compares ONE factor's flip rate with the rerun flip rate on the same decisions (e_F = f_F - r); it never asks whether a decision flips under at least one of several factors, so a union over factors does not enter it. The multiplicity across factors (which of several factors looks significant) is what the Holm correction over the 7 generation-side factors handles, and F2's Holm p = 0.0011 (`s1_factors.csv`) is after it. The concern applies to the **union headline** (P1's 13 of 30; S1.4's 15 of 30), which the per-factor table does not use.

Two separate remarks, both post hoc: (i) F2 is the qwen25 -> qwen3 pair only (3 decisions, all 3 flipped; the null p_i of those decisions under D is 0.000, 0.000, 0.000), so its test rests on one pair and its Holm p comes from a bootstrap over pairs; nothing in the "any of 11" null changes that. (ii) Each e_F subtracts a single observed rerun rate (2 of 30 under D, lower than the expected 11-12%), which if anything makes all e_F larger; the pseudo A/A analysis (`EXPLORATORY_pseudo_aa.md`) subtracts the expected noise instead and still gives F2 an excess of +100.0 points with P(excess <= 0) = 0.000, and every other factor there has P(excess <= 0) of 0.173 or more.

## Caveats (all sections)

- Everything here is post hoc and descriptive; it changes no verdict, gate, hypothesis or pre-registered number. Part B explanations are readings of the stored outputs, not tests; only 1 of the 4 thinking pairs failed, so nothing is estimated about how often small thinking models skip thinking.
- Token counts use the plan's GGUF vocabularies (headers fetched over HTTP, padded to full size, opened vocab-only); for the main study's qwen25 / qwen3 the local Qwen3-8B vocabulary stands in (the Qwen family tokenizer is assumed shared). Cut-off itself uses the runner's `truncated` flag, no tokenizer.
- "Failing" = strict `record_score` < 1 on stress records; cut-off failures are counted whether or not the cut output would have parsed.
- The granite32 thinking-ON arm has 3 trials (600 stress records per suite), not 10; it is not directly comparable in size.
- Think-block counts (B4) look for the literal `<think>` / `</think>` tags in the stored output; a model that marks thinking differently would show 0 (F2 shows 0 as expected).
- Part C: the null uses 20 trials per model and suite, an exchangeability assumption between D and D_AA2 trials, shared pools across pairs, and the proxy for F5/D_KAGGLE; the Monte-Carlo error of the simulated means is about 0.01 (20,000 simulations, sd about 1.3). The observed 13 includes real effects (F2 for qwen25 -> qwen3), which a rerun null cannot reproduce by design.
- The study has only 30 decisions from 10 pairs; labels sit near the +-0.05 gate for many decisions, which is what drives the null count.

## Files created for this analysis

- `scripts/exploratory/posthoc_confirm_cutoff.py`, `posthoc_think_blocks.py`, `posthoc_anyof11.py`, `posthoc_report.py`
- `analysis/exploratory/POSTHOC_A_cutoff_rates.csv`, `POSTHOC_B_pair_numbers.json`, `POSTHOC_B_think_blocks.json`, `POSTHOC_C_anyof11.json`, `POSTHOC_confirm_and_anyof11.md` (this file)

