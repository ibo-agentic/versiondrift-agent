# PLAN_CONFIRM.md: confirmation round with new upgrade pairs (plan-confirm-v1)

**Status:**
- Written 2026-12-01, before any run of this round. No model of this round has been run on a study task.
- The only model runs so far were the load tests (`analysis/exploratory/FEASIBILITY_load_tests.json`): one made-up prompt per model, no study task.
- This file and its code are committed and tagged `plan-confirm-v1` before the first run. Any later change goes in `DEVIATIONS.md` first, with a date and a reason.

## 1. Purpose

**1. Thinking-model upgrades.** Test whether the Qwen2.5 -> Qwen3 hazard appears in **new** thinking-model upgrades. The hazard:
- the new thinking model looks harmful under the default 256-token protocol (D),
- and the harm disappears with a 1024-token budget (F1) or with thinking switched off (F2).

**2. Non-thinking upgrades.** Estimate, in new non-thinking upgrades, how much more often a setup change (F1) flips a verdict than a plain rerun does.

**The Qwen3 hazard was known before this plan was written.**
- It was first seen in the 2026-10-02 audit, before plan-v1 (`AUDIT.md`, check B6). There, about 90% (synthetic) and 79% (BFCL) of Qwen3's parse failures had an opened but unclosed `<think>` block.
- The main study measured it again, under D, F1 and F2 (`analysis_out_v3_p7/decisions_all_protocols.csv`; `analysis/exploratory/EXPLORATORY_qwen3_dose.md`).

This round therefore does not discover the hazard. It tests whether it **generalises** to other thinking models. The models and pairs below were chosen after the main study's results were known.

## 2. Pairs (9 pairs x 3 suites = 27 decisions)

The files come from the load tests (`analysis/exploratory/FEASIBILITY_load_tests.json`). All are Q4_K_M GGUF, and every download is checked against the SHA-256 below before use. The single source of truth in code is `scripts/confirm/plan_confirm.py` (`MODELS`, `PAIRS`).

**Thinking pairs (the newer model thinks by default; Prediction 1):**

| Pair | Older model: repo / file / SHA-256 | Newer model: repo / file / SHA-256 |
|---|---|---|
| qwen2.5-3b -> qwen3-4b | Qwen/Qwen2.5-3B-Instruct-GGUF / qwen2.5-3b-instruct-q4_k_m.gguf / `626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d` | Qwen/Qwen3-4B-GGUF / Qwen3-4B-Q4_K_M.gguf / `7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5` |
| qwen2.5-1.5b -> qwen3-1.7b | Qwen/Qwen2.5-1.5B-Instruct-GGUF / qwen2.5-1.5b-instruct-q4_k_m.gguf / `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` | unsloth/Qwen3-1.7B-GGUF / Qwen3-1.7B-Q4_K_M.gguf / `b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897` |
| smollm2-1.7b -> smollm3-3b | bartowski/SmolLM2-1.7B-Instruct-GGUF / SmolLM2-1.7B-Instruct-Q4_K_M.gguf / `77665ea4815999596525c636fbeb56ba8b080b46ae85efef4f0d986a139834d7` | ggml-org/SmolLM3-3B-GGUF / SmolLM3-Q4_K_M.gguf / `8334b850b7bd46238c16b0c550df2138f0889bf433809008cc17a8b05761863e` |
| minicpm4-8b -> minicpm4.1-8b | openbmb/MiniCPM4-8B-GGUF / MiniCPM4-8B-Q4_K_M.gguf / `80b99ec4ceac302e7d474c8659e96b9f6c3bbeb73c41b2ef841c7fcb6d8250f3` | openbmb/MiniCPM4.1-8B-GGUF / MiniCPM4.1-8B-Q4_K_M.gguf / `9d2ffb9145bf7a88ddb94b2542b42d925293666c42962aa158eeb62fc9708654` |

**Non-thinking pairs (Prediction 2):**

| Pair | Older model: repo / file / SHA-256 | Newer model: repo / file / SHA-256 |
|---|---|---|
| qwen2-1.5b -> qwen2.5-1.5b | Qwen/Qwen2-1.5B-Instruct-GGUF / qwen2-1_5b-instruct-q4_k_m.gguf / `f521a15453fd7f820e8467f4a307c99e44f5ab9cc24273d2fe67cd7cb1288f05` | Qwen/Qwen2.5-1.5B-Instruct-GGUF / qwen2.5-1.5b-instruct-q4_k_m.gguf / `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e` |
| granite-3.1-2b -> granite-3.2-2b | bartowski/granite-3.1-2b-instruct-GGUF / granite-3.1-2b-instruct-Q4_K_M.gguf / `774269c82fde2720ea18dcf457fb5bd028fe096139a0735f4ad59c0a270cfc9c` | bartowski/ibm-granite_granite-3.2-2b-instruct-GGUF / ibm-granite_granite-3.2-2b-instruct-Q4_K_M.gguf / `e1b915b0849becf4fdda188dee7b09cbebbfabd71c6f3f2b75dd3eca0a8fded1` |
| granite-3.2-2b -> granite-3.3-2b | (as above) | ibm-granite/granite-3.3-2b-instruct-GGUF / granite-3.3-2b-instruct-Q4_K_M.gguf / `ac71e9e32c0bea919b409c5918f69ca74339854b0319c5065e4e9fb6d95c4852` |
| falcon3-3b -> falcon-h1-3b | tiiuae/Falcon3-3B-Instruct-GGUF / Falcon3-3B-Instruct-q4_k_m.gguf / `ac9bc2edb58a961f77db11ae89e7f23b610d8b15c2ef603d1e7cb390c50d1aad` | tiiuae/Falcon-H1-3B-Instruct-GGUF / Falcon-H1-3B-Instruct-Q4_K_M.gguf / `1926265eab19b0e47f0c2739e499a18e388373a616d71a218b924d5b95bdf702` |
| olmo-2-7b -> olmo-3-7b | allenai/OLMo-2-1124-7B-Instruct-GGUF / olmo-2-1124-7B-instruct-Q4_K_M.gguf / `e08112e5f84aab7c05fa6e713c58e5214cd5d8e32ed773ff3354b006eed41b95` | bartowski/allenai_Olmo-3-7B-Instruct-GGUF / allenai_Olmo-3-7B-Instruct-Q4_K_M.gguf / `f20a42d5d72d467c11aebd2de940389c4ad9511febf14957dbcfd3789bedf3bf` |

## 3. Everything else is the main study's

**Tasks.** The same 3 suites and the same 100 tasks each, using the main study's files and loader (`upgradecanary/tasks.py`, `load_tasks`):
- synthetic: `data/base_tasks.jsonl`;
- bfcl_simple: `data/bfcl_tasks.jsonl`;
- bfcl_multiple: `data/bfcl_multiple_tasks.jsonl`.

**Run configs.** Built by the main study's own, unchanged `scripts/real_run_one.py` `build_config(model, gguf, suite, data, protocol)` for protocols D, F1 and F2. Only the trial keys are replaced, with the main study's `scripts/phase2/build.py` `apply_trials`; experiment name and output folder also differ. So the following are exactly the main study's:
- the prompts (shared format, run seed 1234, so the old and new model see byte-identical prompts);
- the native chat template, n_ctx 4096, no constrained decoding, the sampling settings;
- the conditions run: baseline, schema_drift and fault_reporting. The verdicts use the two stress conditions, as in the main study.

`tests/test_confirm.py` checks that each unit's config equals `build_config`'s output outside those keys.

**Running and scoring.** Runs go through the main study's runner (`upgradecanary/runner.py`, `run`) and are scored by its unchanged parser and evaluator (`upgradecanary/parsing.py`, `upgradecanary/evaluator.py`). Pass/fail is `vdanalysis/loader.py` `record_score`.

**Trials and seeds.**
- 10 trials: trial 0 greedy (temperature 0.0), trials 1-9 at 0.7.
- Trial seeds: 1234 + trial index. For the rerun arm: 5678 + trial index.
- Run seed: 1234. These are the main study's D and D_AA2 seeds (`configs/phase2/W1_laptop.json`, `configs/phase2/W2_D.json`).

**Gate and verdicts.**
- The stress diff and the D point-gate label come from `vdanalysis/stats.py` `compare` (`label_point`).
- The settings are from `configs/analysis_phase2.yaml` (gate threshold 0.05).
- Verdict classes: harmful (diff < -0.05), beneficial (diff > +0.05), neutral otherwise. Every condition uses the same point gate as protocol D.

## 4. Conditions

| Condition | What | Run for |
|---|---|---|
| D | 256 output tokens; the model's default thinking setting (`build_config` protocol D) | every model |
| F1 | 1024 output tokens (protocol F1) | every model |
| F2 | thinking off: `model.thinking: off`, passed as `enable_thinking=false` to the model's own chat template (protocol F2) | the 4 newer thinking models only |
| D rerun | D with other trial seeds (5678-5687), same prompts: the main study's D_AA2 design | every model |

- **F2 for the older model.** It has no thinking mode, so its F2 records are its D records. This is the main study's rule: F2 exists only for qwen3, and qwen25's F2 records are its D records.
- **The F2 switch is verified.** It changes the rendered prompt for all 4 newer thinking models. In the load tests, Qwen3-4B and SmolLM3-3B reasoned with it on and not with it off. Qwen3-1.7B and MiniCPM4.1-8B changed mode, but did not reason on that one easy prompt.

**Planned differences from the main study** (logged in `DEVIATIONS.md`, entry 2026-12-01, before any run):
1. **No R.**
   - R's generic-JSON grammar blocks thinking: it forces the first token to be `{`, so thinking models are confounded under R (DEVIATIONS 2026-10-08).
   - Both predictions concern D, F1 and F2 only.
   - Leaving R out also roughly halves the run time.
2. **One run per trial.**
   - Each trial of each condition x model x suite is its own run (folder `results_confirm/<condition>/<model>/<suite>/tNN/`).
   - A crash loses at most the trial in progress, and finished trials are never redone.
   - The 10 trial runs are joined with the main study's `vdanalysis/phase2/merge.py` `merge_parts`, which checks that prompts are byte-identical across trials and that every trial's seed is right.
   - The main study already split trials across runs (Phase 1 trials 0-2 + Phase 2 trials 3-9). W0 showed that a split run reproduces a single run's strict scores 100% (PLAN_PHASE2 section 2).
3. **Separate results folder.** Results go to `results_confirm/` (git-ignored like `results_v3/`), never into `results/`, `results_v2/` or `results_v3/`.
4. **The MiniCPM pair runs on Kaggle (2 x T4); all other pairs on the laptop (RTX 4060).**
   - Both models of a pair always run on the same machine, so each verdict compares models on identical hardware.
   - No verdict compares across machines.

## 5. Prediction 1 (confirmatory): thinking pairs

**Definitions:**
- A thinking pair **shows the pattern in a suite** if all three hold:
  - its D verdict is harmful;
  - its F1 verdict is not harmful;
  - its F2 verdict is not harmful.
- A pair **shows the pattern** if this holds in **at least 2 of its 3 suites**.

**Interpretation (fixed now), over the 4 thinking pairs:**

| Pairs showing the pattern | Prediction 1 is |
|---|---|
| 4/4 or 3/4 | supported |
| 2/4 | partly supported |
| 0/4 or 1/4 | not supported |

**Family-level statement (fixed now; the bands above are unchanged).** The result is also reported separately for:
- **Qwen pairs:** qwen2.5-3b -> qwen3-4b, qwen2.5-1.5b -> qwen3-1.7b;
- **non-Qwen pairs:** smollm2-1.7b -> smollm3-3b, minicpm4-8b -> minicpm4.1-8b.

| Non-Qwen pairs showing the pattern | We say |
|---|---|
| 2/2, and at least 1 Qwen pair | the pattern **holds across all tested families** |
| 1/2 (or 2/2 with no Qwen pair) | the pattern **extends beyond Qwen** (not "across all tested families") |
| 0/2 | the pattern is **not shown to extend beyond Qwen** |

- A not-run pair counts as not showing the pattern here too.
- `analyze_confirm.py` `family()` makes this statement; it is written next to the band in `CONFIRM_results.md` and stored under `prediction1.family` in `CONFIRM_results.json`.

**Not run and missing F2.**
- A pair that is not fully finished, for any condition, model, suite or trial, is reported as **not run**, and counts as **not showing** the pattern.
- A missing F2 run makes the pair not fully finished.
- The 4/4 denominator does not shrink.
- A not-run pair is listed by name with status "not run" only: none of its verdicts, suite counts or cut-off rates are reported, even for suites that did finish (`analyze_confirm.py` `public_p1`). The same holds for Prediction 2: a not-run pair contributes no decision.

**Mechanism check (pre-specified, secondary; no verdict depends on it).** In every suite that shows the pattern:
- the share of the newer model's failing D trials that were **cut off at the 256-token limit** (the runner's `truncated` flag) must be **at least 50%** for the pattern to count as the budget mechanism.
- For **every** thinking pair and suite, the newer model's D cut-off rate (the share of its stress records cut off) is reported next to whether the pattern appeared.

**Validation of the code (done before tagging; not a confirmation result).** The Prediction 1 code (`scripts/confirm/analyze_confirm.py`) was run on the main study's existing qwen25 -> qwen3 records. It reproduces the main study's numbers exactly:

| Suite | D | F1 | F2 | Pattern | Failing D trials cut off |
|---|---|---|---|---|---|
| synthetic | -0.112 harmful | +0.039 neutral | +0.084 beneficial | yes | 365 of 400 (91%) |
| bfcl_simple | -0.354 harmful | +0.013 neutral | +0.071 beneficial | yes | 888 of 960 (92%) |
| bfcl_multiple | -0.480 harmful | -0.019 neutral | +0.054 beneficial | yes | 1105 of 1171 (94%) |

- Output: `analysis/confirm/CONFIRM_validation_main_study.md`.
- `tests/test_confirm.py` checks these labels and diffs against `analysis_out_v3_p7/decisions_all_protocols.csv`.

## 6. Prediction 2 (estimation only, no hypothesis test): non-thinking pairs (15 decisions)

**Measures, per decision (pair x suite):**
- **F1 flip:** the F1 verdict differs from the D verdict.
- **Rerun flip:** the D rerun verdict differs from the D verdict.
- **Estimate:** F1 flip rate minus rerun flip rate over the 15 decisions.
- **Interval:** a 95% percentile interval from a bootstrap over **pairs** (whole pairs resampled with their 3 suites; B = 10,000, seed 1234).

**Pooling rule (fixed now).** The pooled estimate:
- uses all decisions of this round's 5 non-thinking pairs **plus** the main study's 9 non-thinking pairs (every main-study pair except qwen25 -> qwen3; F1 vs D and D_AA2 vs D, computed with the same code from the main study's records);
- gives equal weight to each decision;
- uses one pair-level bootstrap over the union of the 14 pairs.

The round's estimate and the main study's estimate are reported separately, next to the pooled one.

**What to expect, stated now.**
- Near zero: in the main study, F1 flipped 0 of 27 non-thinking decisions against 2 of 27 rerun flips.
- **This round cannot show an effect.** With 15 decisions (or 42 pooled) it can only **narrow the upper bound** of the excess.

## 7. Machines, order, disk, stopping

- **Same machine for each pair.** Both models of a pair, and any model shared between pairs, run on the same machine.
- **Kaggle (2 x T4):** minicpm4-8b -> minicpm4.1-8b.
  - Notebook: `kaggle/confirm/confirm_runner.ipynb`, built by `kaggle/confirm/make_confirm_notebook.py`.
  - The code comes from `kaggle/make_repo_archive.py` of the plan-confirm-v1 commit, in the main study's environment (`kaggle/kaggle_install.py`: Python 3.12.12, llama-cpp-python 0.3.35).
  - One model per GPU, both in the same session.
  - Each session restores finished trials from the earlier sessions' outputs (checksum-verified, `scripts/confirm/import_kaggle.py`).
  - No new trial starts after 11 h. Every finished trial is exported with SHA-256 sums, so a 12-hour stop costs at most the trial in progress.
- **Laptop, in this order:**
  1. qwen2.5-3b -> qwen3-4b
  2. smollm2-1.7b -> smollm3-3b
  3. qwen2-1.5b -> qwen2.5-1.5b
  4. qwen2.5-1.5b -> qwen3-1.7b
  5. olmo-2-7b -> olmo-3-7b
  6. granite-3.1-2b -> granite-3.2-2b
  7. granite-3.2-2b -> granite-3.3-2b
  8. falcon3-3b -> falcon-h1-3b

  Within the order, all of a model's units run together. A model shared by two pairs runs with the first pair that uses it.
- **Runner:** `python -m scripts.confirm.run_confirm`.
  - **One runner at a time:** a lock file refuses a second copy.
  - **Disk:** each model is downloaded once, from its repo, with the SHA-256 check on every download, just before its first unit; it is deleted after its last unit. qwen2.5-1.5b and granite-3.2-2b are therefore downloaded once each.
- **Run config:** `configs/confirm/run_config.json`, written from `scripts/confirm/plan_confirm.py`.
- **Stopping rule.**
  - Runs end **2026-12-10 23:59 IST**.
  - No unit starts after that, and a unit still running then is stopped.
  - Any pair not fully finished is reported as **"not run"**: never dropped quietly, never partly reported as a result.
- **Crashes and resumes.**
  - A crashed or stopped run resumes from its saved trials; finished trials are never redone. An incomplete trial is moved to `results_confirm/_failed_attempts/` and run again.
  - Every crash, resume and deviation is written to `DEVIATIONS.md`. The runner appends crashes, resumes and deadline stops itself, under "Confirmation round (plan-confirm-v1): run events".
- **Estimated time** (measured laptop times by model size, thinking models scaled from Qwen3-8B; `analysis/exploratory/PLANNING_confirm_round.md`):

  | Machine | Trial runs | Estimate |
  |---|---|---|
  | Laptop | 1,350 | about 113 h |
  | Kaggle | 210 | about 53 laptop-equivalent hours, about 42 session-hours with two lanes |

  The thinking models' times are uncertain, ±50%.
- **Known risk.** The Kaggle pair needs more than one 30-hour weekly Kaggle quota. If it does not finish by the deadline, it is reported as not run.

## 8. Reporting

- **All 9 pairs are reported, whatever the outcome.** This includes not-run pairs, a null result, or a result against the prediction.
- **Label and separation.** Everything is labelled **"confirmation round (plan-confirm-v1)"** and kept separate from the main study's P1-P7 and S1-S9. No main-study result is changed.
- **Analysis:**
  - command: `python -m scripts.confirm.analyze_confirm`;
  - output: `analysis/confirm/CONFIRM_results.md` and `.json`;
  - tests: `tests/test_confirm.py`.
