**EXPLORATORY, post hoc. Not pre-registered. Existing D, F1 and F2 records only, no reruns; descriptive.** Script: `scripts/exploratory/qwen3_got_worse_export.py`. Data: `EXPLORATORY_qwen3_got_worse.xlsx` (two sheets).

# qwen25 -> qwen3: the questions that got worse

**Definitions.**
- A question is one task under one stress condition (schema_drift or fault_reporting).
- A model is 'right' on a question when it passed in 6 or more of its 10 trials (the item-level rule).
- **Got worse under D** = qwen25 right and qwen3 not right, both under the default protocol (256 tokens, qwen3 thinking on by default).
- **F1** = the same with 1024 tokens. **F2** = qwen3 with thinking switched off (256 tokens).
- **Sheet 2** compares qwen3 under F2 with qwen25 under D: qwen25 has no thinking mode, and the F2 decision pairs it with its D run.
- 'Cut off' = the output hit the 256-token limit, or contains `<think>` without `</think>`.
- Outputs in the file are the greedy trial (trial 0). When qwen3's greedy trial was nevertheless correct, the first failing trial is shown in an extra column.

**Questions in the W6 human-label sample are left out.** Every question that appears anywhere in the W6 sample (any model, protocol or trial) is excluded from both sheets and from every count below, so that no answer key or model output for a sampled question is shown. The sample was rebuilt in memory with the committed sampling code (same seed, same data); nothing under `w6_labels/` was read, the excluded questions are not listed, and the rebuilt sample was not compared with the private sample file.

## 1. Questions that got worse under D

**172 questions** are exported (fault_reporting 82, schema_drift 90; by suite: bfcl_multiple 83, bfcl_simple 64, synthetic 25).

**Did qwen3 run out of room?**
- Cut off in the greedy trial: 141 of 172 (82%).
- Cut off in 6 or more of its 10 trials: 146 (85%).
- Cut off at least once: 172 (100%).

**Why qwen3 failed** (most common failure type among its failing trials on that question):
- unparsed/broken output: 169 (98%)
- wrong/invalid arguments: 2 (1%)
- fault-reporting wrong status: 1 (1%)

**Does qwen3 get these right with more room or without thinking?**
- With 1024 tokens (F1): right on 151 of 172 (88%).
- With thinking off (F2): right on 165 of 172 (96%).
- Right under both: 146. Right under neither: 2.

## 2. Questions where qwen3 is still worse with thinking off (F2)

**9 questions**: qwen25 right and qwen3 under F2 not right (fault_reporting 3, schema_drift 6). 7 of them also got worse under D. The other 2 got worse only once thinking was switched off.

Why qwen3 (F2) failed:
- wrong/invalid arguments: 6
- fault-reporting wrong status: 3

## In plain words

- Under the default setup, 172 questions (W6-sampled questions excluded) went from right for qwen25 to wrong for qwen3.
- Most of these failures are qwen3 running out of tokens while thinking: 146 of the 172 were cut off in most trials. Given more room (F1) it gets 151 of them right; with thinking switched off (F2), 165.
- A smaller set of questions (9) stays worse even with thinking off.
  - These are ordinary mistakes, mainly in the failure types listed in section 2, not cut-offs.
  - They are the part of the qwen25 -> qwen3 difference that is not explained by the token budget.

**Caveats.**
- The 6-of-10 rule counts a 5/10 tie as wrong. The greedy output is one example per model, not the whole picture of 10 trials.
- 'Correct answer' for schema_drift items is the expected call with the original field names. The scorer accepts the call adapted to the schema change (see the change column).
- Leaving out the W6-sampled questions makes the counts here smaller than in `EXPLORATORY_item_level_flips.md`, which uses all questions.
