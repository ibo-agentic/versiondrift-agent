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
