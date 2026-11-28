**EXPLORATORY, post hoc, not pre-registered. Sensitivity check on bfcl_simple only. Existing data only, no reruns.** Rule fixed before any added-task verdict was computed: `analysis/exploratory/EXPLORATORY_PLAN_w3_reference.md`, tag plan-w3-reference (commit c41e909); the plan's disclosure explains why the analysis is not blind. Script: `scripts/exploratory/wrong_calls_w3_reference.py`.

# Wrong calls against a reference built from different tasks (W3 added tasks, bfcl_simple)

**Reference** = the S3 four-class verdict of the main arm (W3_D / W3_R) on the **91 added bfcl_simple tasks only** (both models, 10 trials, stress conditions, 95% CI gate for harmful/beneficial, neutral if the 90% interval lies inside +/-0.05, otherwise inconclusive; task bootstrap B = 10,000, seed 1234). **Scored calls** = the main arm (D / R) on the **original 100 tasks** (no task in common with the reference: checked, 0 of 91). Decisions: the 10 upgrades on bfcl_simple, per protocol. Bootstrap intervals resample upgrade pairs (here one decision per pair), B = 10,000, seed 1234.

## Pre-check: parameter-type signature mix (task metadata only)

| Signature (BFCL stratum) | Original 100 | Added 91 |
|---|---|---|
| `string,string,string` | 18 (18%) | 17 (19%) |
| `string,string` | 17 (17%) | 15 (16%) |
| `integer,string,string` | 16 (16%) | 15 (16%) |
| `integer,integer,string` | 9 (9%) | 8 (9%) |
| `integer,string` | 6 (6%) | 5 (5%) |
| `boolean,string` | 5 (5%) | 4 (4%) |
| `integer,integer,integer` | 5 (5%) | 4 (4%) |
| `boolean,string,string` | 4 (4%) | 4 (4%) |
| `integer,integer` | 4 (4%) | 4 (4%) |
| `boolean,integer,string` | 3 (3%) | 3 (3%) |
| `integer,integer,number` | 3 (3%) | 3 (3%) |
| `integer` | 2 (2%) | 2 (2%) |
| `integer,number,string` | 2 (2%) | 2 (2%) |
| `boolean,integer` | 2 (2%) | 1 (1%) |
| `boolean,boolean,string` | 1 (1%) | 0 (0%) |
| `integer,integer,other` | 1 (1%) | 0 (0%) |
| `integer,number` | 1 (1%) | 0 (0%) |
| `integer,string,string,string` | 0 (0%) | 1 (1%) |
| `number,string` | 1 (1%) | 0 (0%) |
| `number,string,string` | 0 (0%) | 1 (1%) |
| `other,string,string` | 0 (0%) | 1 (1%) |
| `string` | 0 (0%) | 1 (1%) |

Total variation distance between the two mixes: 0.073 (0 = identical mix, 1 = no overlap). 22 strata.

## Reference decisions

| Protocol | Upgrade | W3 reference: stress diff on 91 added tasks | W3 reference class | A/A reference class (original tasks) | Main run, 10 trials: diff on original 100 / four-class / forced |
|---|---|---|---|---|---|
| D | mistral_v01->mistral_v02 | -0.007 | **neutral** | inconclusive | +0.009 / neutral / neutral |
| D | mistral_v02->mistral_v03 | +0.103 | **beneficial** | beneficial | +0.098 / beneficial / beneficial |
| D | qwen2->qwen25 | +0.132 | **beneficial** | beneficial | +0.131 / beneficial / beneficial |
| D | qwen25->qwen3 | -0.358 | **harmful** | harmful | -0.354 / harmful / harmful |
| D | llama3->llama31 | -0.053 | **harmful** | inconclusive | -0.036 / inconclusive / neutral |
| D | phi3_mini->phi35_mini | -0.040 | **inconclusive** | inconclusive | +0.015 / inconclusive / neutral |
| D | phi35_mini->phi4_mini | +0.068 | **beneficial** | inconclusive | +0.024 / inconclusive / neutral |
| D | granite30->granite31 | -0.014 | **neutral** | inconclusive | +0.021 / neutral / neutral |
| D | granite31->granite32 | +0.014 | **neutral** | neutral | +0.014 / neutral / neutral |
| D | gemma2_2b->gemma3_4b | +0.040 | **inconclusive** | inconclusive | +0.039 / inconclusive / neutral |
| R | mistral_v01->mistral_v02 | +0.053 | **beneficial** | neutral | +0.059 / beneficial / beneficial |
| R | mistral_v02->mistral_v03 | +0.078 | **beneficial** | beneficial | +0.076 / beneficial / beneficial |
| R | qwen2->qwen25 | +0.132 | **beneficial** | beneficial | +0.130 / beneficial / beneficial |
| R | qwen25->qwen3 | -0.037 | **inconclusive** | inconclusive | -0.021 / inconclusive / neutral |
| R | llama3->llama31 | -0.071 | **harmful** | inconclusive | -0.056 / harmful / harmful |
| R | phi3_mini->phi35_mini | -0.042 | **inconclusive** | inconclusive | +0.016 / inconclusive / neutral |
| R | phi35_mini->phi4_mini | +0.079 | **beneficial** | inconclusive | +0.032 / inconclusive / neutral |
| R | granite30->granite31 | -0.018 | **neutral** | inconclusive | +0.018 / neutral / neutral |
| R | granite31->granite32 | +0.015 | **neutral** | neutral | +0.020 / neutral / neutral |
| R | gemma2_2b->gemma3_4b | +0.024 | **inconclusive** | inconclusive | +0.031 / inconclusive / neutral |

- **D:** W3 reference definite in **8 of 10** decisions (meets the plan's minimum of 8; method comparison allowed). W3 and A/A references both definite in 4; they agree in 4 of 4.
- **R:** W3 reference definite in **7 of 10** decisions (below the plan's minimum of 8; descriptive only, no method comparison). W3 and A/A references both definite in 4; they agree in 3 of 4.

## Wrong calls by trials per call

Cells: wrong / calls, wrong / definite calls, definite / calls (coverage), each with a 95% interval over upgrade pairs. Decisions whose W3 reference is inconclusive are left out. Serious = harmful vs beneficial.

### D, all 10 decisions

| Version | Reference decisions | Wrong / all calls | Wrong / definite calls | Coverage | Serious |
|---|---|---|---|---|---|
| 1 trial, forced | 8 | 27 / 80 = **33.8%** [5.7, 63.3] | 27 / 80 = 33.8% [5.7, 63.3] | 80 / 80 = 100.0% [100.0, 100.0] | 0 |
| 1 trial, inconclusive allowed | 8 | 5 / 80 = **6.2%** [0.0, 17.1] | 5 / 42 = 11.9% [0.0, 42.9] | 42 / 80 = 52.5% [26.0, 78.9] | 0 |
| 3 trials, forced | 8 | 8 / 24 = **33.3%** [0.0, 66.7] | 8 / 24 = 33.3% [0.0, 66.7] | 24 / 24 = 100.0% [100.0, 100.0] | 0 |
| 3 trials, inconclusive allowed | 8 | 2 / 24 = **8.3%** [0.0, 26.7] | 2 / 17 = 11.8% [0.0, 35.3] | 17 / 24 = 70.8% [38.1, 100.0] | 0 |
| 5 trials, forced | 8 | 4 / 16 = **25.0%** [0.0, 57.1] | 4 / 16 = 25.0% [0.0, 57.1] | 16 / 16 = 100.0% [100.0, 100.0] | 0 |
| 5 trials, inconclusive allowed | 8 | 0 / 16 = **0.0%** [0.0, 0.0] | 0 / 10 = 0.0% [0.0, 0.0] | 10 / 16 = 62.5% [31.2, 90.0] | 0 |
| 10 trials, forced | 8 | 2 / 8 = **25.0%** [0.0, 57.1] | 2 / 8 = 25.0% [0.0, 57.1] | 8 / 8 = 100.0% [100.0, 100.0] | 0 |
| 10 trials, inconclusive allowed | 8 | 0 / 8 = **0.0%** [0.0, 0.0] | 0 / 6 = 0.0% [0.0, 0.0] | 6 / 8 = 75.0% [42.9, 100.0] | 0 |

### D, without qwen25->qwen3

| Version | Reference decisions | Wrong / all calls | Wrong / definite calls | Coverage | Serious |
|---|---|---|---|---|---|
| 1 trial, forced | 7 | 27 / 70 = **38.6%** [8.3, 70.0] | 27 / 70 = 38.6% [8.3, 70.0] | 70 / 70 = 100.0% [100.0, 100.0] | 0 |
| 1 trial, inconclusive allowed | 7 | 5 / 70 = **7.1%** [0.0, 20.0] | 5 / 32 = 15.6% [0.0, 59.3] | 32 / 70 = 45.7% [20.0, 74.0] | 0 |
| 3 trials, forced | 7 | 8 / 21 = **38.1%** [0.0, 73.3] | 8 / 21 = 38.1% [0.0, 73.3] | 21 / 21 = 100.0% [100.0, 100.0] | 0 |
| 3 trials, inconclusive allowed | 7 | 2 / 21 = **9.5%** [0.0, 28.6] | 2 / 14 = 14.3% [0.0, 42.9] | 14 / 21 = 66.7% [33.3, 100.0] | 0 |
| 5 trials, forced | 7 | 4 / 14 = **28.6%** [0.0, 66.7] | 4 / 14 = 28.6% [0.0, 66.7] | 14 / 14 = 100.0% [100.0, 100.0] | 0 |
| 5 trials, inconclusive allowed | 7 | 0 / 14 = **0.0%** [0.0, 0.0] | 0 / 8 = 0.0% [0.0, 0.0] | 8 / 14 = 57.1% [25.0, 87.5] | 0 |
| 10 trials, forced | 7 | 2 / 7 = **28.6%** [0.0, 66.7] | 2 / 7 = 28.6% [0.0, 66.7] | 7 / 7 = 100.0% [100.0, 100.0] | 0 |
| 10 trials, inconclusive allowed | 7 | 0 / 7 = **0.0%** [0.0, 0.0] | 0 / 5 = 0.0% [0.0, 0.0] | 5 / 7 = 71.4% [33.3, 100.0] | 0 |

### R, all 10 decisions (descriptive only: fewer than 8 definite references)

| Version | Reference decisions | Wrong / all calls | Wrong / definite calls | Coverage | Serious |
|---|---|---|---|---|---|
| 1 trial, forced | 7 | 22 / 70 = **31.4%** [6.7, 60.0] | 22 / 70 = 31.4% [6.7, 60.0] | 70 / 70 = 100.0% [100.0, 100.0] | 1 |
| 1 trial, inconclusive allowed | 7 | 1 / 70 = **1.4%** [0.0, 4.4] | 1 / 33 = 3.0% [0.0, 15.0] | 33 / 70 = 47.1% [25.7, 71.1] | 0 |
| 3 trials, forced | 7 | 6 / 21 = **28.6%** [0.0, 58.3] | 6 / 21 = 28.6% [0.0, 58.3] | 21 / 21 = 100.0% [100.0, 100.0] | 0 |
| 3 trials, inconclusive allowed | 7 | 0 / 21 = **0.0%** [0.0, 0.0] | 0 / 14 = 0.0% [0.0, 0.0] | 14 / 21 = 66.7% [38.1, 91.7] | 0 |
| 5 trials, forced | 7 | 2 / 14 = **14.3%** [0.0, 44.4] | 2 / 14 = 14.3% [0.0, 44.4] | 14 / 14 = 100.0% [100.0, 100.0] | 0 |
| 5 trials, inconclusive allowed | 7 | 0 / 14 = **0.0%** [0.0, 0.0] | 0 / 12 = 0.0% [0.0, 0.0] | 12 / 14 = 85.7% [55.6, 100.0] | 0 |
| 10 trials, forced | 7 | 1 / 7 = **14.3%** [0.0, 44.4] | 1 / 7 = 14.3% [0.0, 44.4] | 7 / 7 = 100.0% [100.0, 100.0] | 0 |
| 10 trials, inconclusive allowed | 7 | 0 / 7 = **0.0%** [0.0, 0.0] | 0 / 6 = 0.0% [0.0, 0.0] | 6 / 7 = 85.7% [55.6, 100.0] | 0 |

### R, without qwen25->qwen3 (descriptive only: fewer than 8 definite references)

| Version | Reference decisions | Wrong / all calls | Wrong / definite calls | Coverage | Serious |
|---|---|---|---|---|---|
| 1 trial, forced | 7 | 22 / 70 = **31.4%** [6.7, 60.0] | 22 / 70 = 31.4% [6.7, 60.0] | 70 / 70 = 100.0% [100.0, 100.0] | 1 |
| 1 trial, inconclusive allowed | 7 | 1 / 70 = **1.4%** [0.0, 4.4] | 1 / 33 = 3.0% [0.0, 15.0] | 33 / 70 = 47.1% [26.0, 71.2] | 0 |
| 3 trials, forced | 7 | 6 / 21 = **28.6%** [0.0, 58.4] | 6 / 21 = 28.6% [0.0, 58.4] | 21 / 21 = 100.0% [100.0, 100.0] | 0 |
| 3 trials, inconclusive allowed | 7 | 0 / 21 = **0.0%** [0.0, 0.0] | 0 / 14 = 0.0% [0.0, 0.0] | 14 / 21 = 66.7% [38.1, 91.7] | 0 |
| 5 trials, forced | 7 | 2 / 14 = **14.3%** [0.0, 44.4] | 2 / 14 = 14.3% [0.0, 44.4] | 14 / 14 = 100.0% [100.0, 100.0] | 0 |
| 5 trials, inconclusive allowed | 7 | 0 / 14 = **0.0%** [0.0, 0.0] | 0 / 12 = 0.0% [0.0, 0.0] | 12 / 14 = 85.7% [55.6, 100.0] | 0 |
| 10 trials, forced | 7 | 1 / 7 = **14.3%** [0.0, 44.4] | 1 / 7 = 14.3% [0.0, 44.4] | 7 / 7 = 100.0% [100.0, 100.0] | 0 |
| 10 trials, inconclusive allowed | 7 | 0 / 7 = **0.0%** [0.0, 0.0] | 0 / 6 = 0.0% [0.0, 0.0] | 6 / 7 = 85.7% [55.6, 100.0] | 0 |

## Method comparison: 3 trials, inconclusive allowed minus 10 trials, forced

Paired bootstrap over upgrade pairs (both methods scored on the same resample). Per the plan, one method is called better only if the 95% CI excludes 0.

| Protocol | Decisions | Rate | Difference (pts) | 95% CI (pts) | CI excludes 0? |
|---|---|---|---|---|---|
| D | all 10 decisions | wrong over all calls | -16.7 | -55.6 to +19.0 | no |
| D | all 10 decisions | wrong over definite calls | -13.2 | -55.6 to +21.0 | no |
| D | without qwen25->qwen3 | wrong over all calls | -19.0 | -62.5 to +22.2 | no |
| D | without qwen25->qwen3 | wrong over definite calls | -14.3 | -60.0 to +25.6 | no |

Not computed for R: fewer than 8 definite references (plan, interpretation rule 3).

## Deviations from the plan, and choices the plan left open

- **No change to the rule.** Reference, scored calls, versions, exclusions, measures, bootstrap and suite are as written at tag plan-w3-reference.
- **Which methods are compared (not named in the plan).** The paired comparison uses the same pair as `EXPLORATORY_wrong_calls_coverage.md`: "3 trials, inconclusive allowed" minus "10 trials, forced". No other pair was computed.
- **Minimum-size rule, as read here.** The rule counts definite references among a protocol's 10 bfcl_simple decisions.
  - D has 8, so D is compared. That includes the "without qwen25->qwen3" subset, which has 7 definite references.
  - R has 7, so R is descriptive only: no paired difference was computed for R, in either subset.
- **Output files.** The plan names one CSV. There are two: the version table, and a per-decision table with every call.

## Plain-language summary

- **The two task sets are comparable.** The parameter-type mix of the 91 added bfcl_simple tasks is close to the original 100 (total variation distance 0.073 across 22 strata), so the reference is not built on a visibly different kind of task.
- **How many references are usable.**
  - D: the W3 reference is definite for 8 of the 10 decisions. R: 7 of 10, so R is descriptive only by the plan's rule.
  - Where both the W3 and the A/A reference are definite, they agree on 4 of 4 under D and 3 of 4 under R. The R disagreement is mistral_v01 -> v02: W3 says beneficial (+0.053), A/A says neutral.
  - The W3 reference is definite for decisions where the A/A reference is inconclusive: 4 under D and 3 under R. Examples under D: llama3 -> llama31 harmful (-0.053), phi35_mini -> phi4_mini beneficial (+0.068).
- **Forced calls are wrong more often against this reference than against the A/A reference.**

  | Method | D, W3 reference | D, A/A reference | R, W3 reference (descriptive) | R, A/A reference |
  |---|---|---|---|---|
  | 1 trial, forced | 27 / 80 = 33.8% | 18.3% | 22 / 70 = 31.4% | 19.3% |
  | 10 trials, forced | 2 / 8 = 25.0% | 11.1% | 1 / 7 = 14.3% | 13.3% |

  This fits the earlier concern that the A/A reference shares tasks with the scored calls and makes forced calls look better than they are. These are also small numbers: 8 and 7 decisions, with very wide intervals (D 1 trial forced: 5.7% to 63.3%).
- **Inconclusive-allowed calls are again rarely wrong. On these decisions, the calls they decline are exactly the ones the forced verdict gets wrong.**
  - D, 10 trials: 0 of 8 wrong, inconclusive on 2.
  - R, 10 trials: 0 of 7 wrong, inconclusive on 1.
  - The 2 D decisions where the 10-trial forced verdict is wrong (llama3 -> llama31: neutral vs harmful; phi35_mini -> phi4_mini: neutral vs beneficial) are the 2 the four-class rule calls inconclusive.
  - All errors here are mild (neutral against harmful or beneficial), except 1 serious error in R at 1 trial forced.
- **The method comparison is not significant.** Under D, "3 trials + inconclusive" minus "10 trials forced" is -16.7 points (95% CI -55.6 to +19.0) over all calls, and -19.0 points (-62.5 to +22.2) without qwen25 -> qwen3. The CI includes 0, so by the plan's rule the data do not show either method to be better. R was not compared.
- **What this weakens or qualifies.**
  - The earlier forced-call error rates (about 11-19% against the A/A reference) are probably too low. Against a reference on different tasks they are 25-34% under D. But that difference mixes two things the analysis cannot separate (plan, known limits): wrong calls, and upgrades that really behave differently on other tasks.
  - The low error rate of the inconclusive-allowed method holds here too, but it rests on 6 to 42 definite calls per version (6 at 10 trials), so a 0% means "none of a handful".
  - The gain comes with low coverage: 52% (D) and 47% (R) of single-trial calls are definite, against 72% and 69% in the coverage report.
  - No method comparison reaches the plan's bar.
  - This is a post hoc sensitivity check on one suite (bfcl_simple). It is not blind: full-task-set results had been seen (see the plan's disclosure).
