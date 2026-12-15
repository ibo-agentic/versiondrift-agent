**POST HOC - not pre-registered. Exploratory follow-up to A3. Read only: GGUF headers, results_v2/results_v3/results_confirm; nothing rerun, no model run, no pre-registered file changed.**

# A3b. Chat templates that insert the current date

## Plain-English summary

1. **Which models.** Of the 16 confirmation-round models, exactly two have a chat template that inserts today's date into the system prompt: **smollm3-3b** and **granite-3.3-2b** (`strftime_now`). smollm2-1.7b, granite-3.2-2b and the other 14 do not. Of the main-study models, the 5 whose GGUF is still on disk (granite-3.2-8b, Qwen3-8B, mistral v0.1, v0.2, v0.3) have no date in the template; for the other 11 the file is gone, so I rely on behaviour: in every one of the 16 main-study models the greedy trial is byte-identical between D and D_AA2 (runs made weeks apart), which a date in the prompt would break.
2. **How it is filled.** llama-cpp-python's `strftime_now` is `datetime.now().strftime(f)`, the machine's local clock, evaluated every time a prompt is rendered, i.e. for every request. So the date is the day of the request, not of the run's start.
3. **smollm2 -> smollm3 (Prediction 1 pair).** The date does not drive the result. D_RERUN, made on a different day, gives **harmful in the same three suites** (stress diffs D -0.122, -0.265, -0.234; D_RERUN -0.124, -0.281, -0.257). smollm3-3b's cut-off rate is 72%, 85%, 85% under D and 74%, 87%, 88% under D_RERUN. But the date does change smollm3's individual outputs: only 7% of its greedy outputs are identical between the two days.
4. **granite 3.2 -> 3.3** is harmful in all three suites under both D and D_RERUN. Across all 27 pair-suite verdicts of the round, **0 differ between D and D_RERUN** (including every pair with an affected model).
5. **Direct evidence that the date is what changes the outputs:** for granite-3.3-2b the one suite whose D and D_RERUN greedy runs happened on the same local day (bfcl_multiple, Dec 14) is 300 of 300 identical; the two suites run on different days are 68% and 74% identical. smollm2's template has no date. Old and new model of a pair did get different dates in the same condition, but only the new model's prompt contains one.

Caveats: dates are the laptop's local time (India Standard Time, UTC+5:30); a date change is a prompt change, so D and D_RERUN differ in date and in seed at once, and F1/F2 add further date differences; the check shows the date does not change the verdicts here, not that the date effect is zero.

---

## 1. Templates that insert the date

| GGUF | Inserts the current date (`strftime_now`) | Any other date/today word |
|---|---|---|
| confirm:falcon-h1-3b | no | no |
| confirm:falcon3-3b | no | no |
| confirm:granite-3.1-2b | no | no |
| confirm:granite-3.2-2b | no | no |
| confirm:granite-3.3-2b | **yes** | no |
| confirm:minicpm4-8b | no | no |
| confirm:minicpm4.1-8b | no | no |
| confirm:olmo-2-7b | no | no |
| confirm:olmo-3-7b | no | no |
| confirm:qwen2-1.5b | no | no |
| confirm:qwen2.5-1.5b | no | no |
| confirm:qwen2.5-3b | no | no |
| confirm:qwen3-1.7b | no | no |
| confirm:qwen3-4b | no | no |
| confirm:smollm2-1.7b | no | no |
| confirm:smollm3 | **yes** | no |
| confirm:smollm3-3b | **yes** | no |
| main:Qwen3-8B-Q4_K_M.gguf | no | no |
| main:ibm-granite_granite-3.2-8b-instruct-Q4_K_M.gguf | no | no |
| main:mistral-7b-instruct-v0.1-q4_k_m.gguf | no | no |
| main:mistral-7b-instruct-v0.2-q4_k_m.gguf | no | no |
| main:mistral-7b-instruct-v0.3-q4_k_m.gguf | no | no |

`confirm:granite-3.3-2b` template excerpt around the call: `]['content'] %}\n     {%- set loop_messages = messages[1:] %}\n {%- else %}\n     {%- set system_message = " Knowledge Cutoff Date: April 2024.\n Today's Date: " + strftime_now('%B %d, %Y') + ". You are Granite, developed by IBM." %}\n     {%- if available_tools and documents %}\n         {%- set system_message = system_message + " You are a helpful assistant with access to the following tools. `

`confirm:smollm3-3b` template excerpt around the call: `_override", "").rstrip() -}}\n  {{- "<|im_end|>\n" -}}\n{%- else -%}\n  {{- "## Metadata\n\n" -}}\n  {{- "Knowledge Cutoff Date: June 2025\n" -}}\n  {%- set today = strftime_now("%d %B %Y") -%}\n  {{- "Today Date: " ~ today ~ "\n" -}}\n  {{- "Reasoning Mode: " + reasoning_mode + "\n\n" -}}\n  \n  {{- "## Custom Instructions\n\n" -}}\n  {%- if custom_instructions -%}\n    {{- custom_instructions + "\n`

The date goes into the **system prompt**; the study's client renders the template itself for every request (`upgradecanary/model/llama_cpp_client.py:349-353`, native chat wrapping) through llama-cpp-python's `Jinja2ChatFormatter`, whose `strftime_now` is `datetime.now().strftime(f)` (`llama_cpp/llama_chat_format.py:238-239`, passed to the template at `280`). The study passes no `date_string` or similar override. Both templates give the date to the day only, so two requests differ only if they fall on different calendar days. `confirm:smollm3` is a second copy of the smollm3 header kept for vocabulary work; the confirmation models without a row above are covered by the table. Main-study models whose GGUF is no longer on disk (11 of 16) could not be read; see section 2b.

## 2. Run dates

### 2a. Confirmation round (local start/finish dates of the 30 units per condition; 3 suites x 10 trials)

| Model | Condition | Units | First start | Last finish | Units per start day | Units crossing midnight |
|---|---|---|---|---|---|---|
| smollm2-1.7b | D | 30 | Dec 09 19:29 | Dec 09 20:23 | 12-09: 30 | 0 |
| smollm2-1.7b | F1 | 30 | Dec 09 20:23 | Dec 10 03:53 | 12-09: 4, 12-10: 26 | 0 |
| smollm2-1.7b | D_RERUN | 30 | Dec 10 03:53 | Dec 10 04:50 | 12-10: 30 | 0 |
| smollm3-3b (date) | D | 30 | Dec 10 04:56 | Dec 10 22:49 | 12-10: 30 | 0 |
| smollm3-3b (date) | F1 | 30 | Dec 10 22:50 | Dec 11 14:54 | 12-10: 4, 12-11: 26 | 1 |
| smollm3-3b (date) | F2 | 30 | Dec 11 14:54 | Dec 11 16:03 | 12-11: 30 | 0 |
| smollm3-3b (date) | D_RERUN | 30 | Dec 11 16:03 | Dec 12 00:56 | 12-11: 27, 12-12: 3 | 1 |
| granite-3.2-2b | D | 30 | Dec 13 18:24 | Dec 13 19:50 | 12-13: 30 | 0 |
| granite-3.2-2b | F1 | 30 | Dec 13 19:50 | Dec 13 21:18 | 12-13: 30 | 0 |
| granite-3.2-2b | D_RERUN | 30 | Dec 13 21:18 | Dec 13 22:45 | 12-13: 30 | 0 |
| granite-3.3-2b (date) | D | 30 | Dec 13 22:45 | Dec 14 02:17 | 12-13: 18, 12-14: 12 | 0 |
| granite-3.3-2b (date) | F1 | 30 | Dec 14 02:17 | Dec 14 03:27 | 12-14: 30 | 0 |
| granite-3.3-2b (date) | D_RERUN | 30 | Dec 14 03:27 | Dec 14 04:38 | 12-14: 30 | 0 |

So within one condition the date-template models' own requests span two days (granite-3.3-2b D: 18 units on Dec 13, 12 on Dec 14; smollm3-3b D_RERUN: 27 on Dec 11, 3 on Dec 12, one unit crossing midnight, so its requests inside that unit got two different dates). D and D_RERUN never share a day for smollm3-3b; for granite-3.3-2b they share Dec 14.

### 2b. Main study (16 models): greedy trial D vs D_AA2, and the dates of the runs (run-manifest creation dates)

| Model | Greedy outputs identical (D vs D_AA2) | D dates | D_AA2 dates |
|---|---|---|---|
| gemma2_2b | 900 of 900 | 2026-10-04, 2026-10-19 | 2026-11-06 |
| gemma3_4b | 900 of 900 | 2026-10-04, 2026-10-19 | 2026-11-06 |
| granite30 | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| granite31 | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| granite32 | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| llama3 | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| llama31 | 900 of 900 | 2026-10-04, 2026-10-19 | 2026-11-06 |
| mistral_v01 | 900 of 900 | 2026-10-04, 2026-10-19 | 2026-11-06 |
| mistral_v02 | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| mistral_v03 | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-06, 2026-11-07 |
| phi35_mini | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| phi3_mini | 900 of 900 | 2026-10-04, 2026-10-19 | 2026-11-06 |
| phi4_mini | 900 of 900 | 2026-10-05, 2026-10-20 | 2026-11-07 |
| qwen2 | 900 of 900 | 2026-10-04, 2026-10-19 | 2026-11-06 |
| qwen25 | 900 of 900 | 2026-10-04, 2026-10-05, 2026-10-19, 2026-10-20 | 2026-11-06 |
| qwen3 | 900 of 900 | 2026-10-05, 2026-10-20, 2026-10-21 | 2026-11-07, 2026-11-08 |

D is built from Phase 1 (Oct 4-5) and Phase 2 (Oct 19-21) parts, D_AA2 was run on Nov 6-8; the greedy trial 0 comes from different days than D_AA2's in every model and is identical in every record, so no main-study model is affected.

## 3. smollm2-1.7b -> smollm3-3b (Prediction 1 pattern)

| Suite | D stress diff, verdict | D_RERUN stress diff, verdict | D greedy trial only | D_RERUN greedy trial only | Cut-off rate of the NEW model, D / D_RERUN | Cut-off rate of the OLD model, D / D_RERUN |
|---|---|---|---|---|---|---|
| synthetic | -0.122 harmful | -0.124 harmful | -0.050 neutral | -0.025 neutral | 71.5% / 74.2% | 1.8% / 1.6% |
| bfcl_simple | -0.265 harmful | -0.281 harmful | -0.165 harmful | -0.170 harmful | 85.0% / 87.1% | 3.9% / 4.3% |
| bfcl_multiple | -0.234 harmful | -0.257 harmful | -0.210 harmful | -0.230 harmful | 85.5% / 87.9% | 4.0% / 2.9% |

Stress diff = new minus old, mean of the schema_drift and fault_reporting differences, point gate +/-0.05, all 10 trials; 'greedy trial only' uses trial 0 alone (seed unused, so it isolates the day from the seed). Cut-off = share of the stress-condition outputs that hit the 256-token limit.

**Reading.** D_RERUN is harmful in the same suites as D, with diffs within about 0.025 of D's, and the cut-off rates are within about 3 points. The date does not drive the Prediction 1 result for this pair. On the greedy trial alone the synthetic suite is neutral under both days (and bfcl_simple, bfcl_multiple harmful under both).

## 4. granite-3.2-2b -> granite-3.3-2b, and every other pair

| Suite | D stress diff, verdict | D_RERUN stress diff, verdict | D greedy trial only | D_RERUN greedy trial only | Cut-off rate of the NEW model, D / D_RERUN | Cut-off rate of the OLD model, D / D_RERUN |
|---|---|---|---|---|---|---|
| synthetic | -0.174 harmful | -0.143 harmful | -0.150 harmful | -0.130 harmful | 0.1% / 0.1% | 1.1% / 1.4% |
| bfcl_simple | -0.145 harmful | -0.147 harmful | -0.150 harmful | -0.150 harmful | 0.3% / 0.5% | 1.1% / 1.1% |
| bfcl_multiple | -0.169 harmful | -0.168 harmful | -0.190 harmful | -0.190 harmful | 0.1% / 0.1% | 0.2% / 0.4% |

Verdicts that differ between D and D_RERUN, over all 27 pair-suites of the round (9 pairs x 3 suites): **0**.

Per-model stress score (mean over stress conditions, all trials), D -> D_RERUN, for synthetic / bfcl_simple / bfcl_multiple, and the mean absolute change:

| Model | Score D -> D_RERUN per suite | Mean absolute change |
|---|---|---|
| falcon-h1-3b | 0.957->0.927 / 0.711->0.672 / 0.800->0.753 | 0.038 |
| falcon3-3b | 0.795->0.774 / 0.714->0.705 / 0.733->0.697 | 0.022 |
| granite-3.1-2b | 0.914->0.909 / 0.851->0.849 / 0.850->0.847 | 0.003 |
| granite-3.2-2b | 0.911->0.888 / 0.852->0.858 / 0.843->0.844 | 0.010 |
| granite-3.3-2b **(date in template)** | 0.738->0.745 / 0.707->0.711 / 0.673->0.675 | 0.004 |
| minicpm4-8b | 0.840->0.836 / 0.793->0.786 / 0.738->0.729 | 0.007 |
| minicpm4.1-8b | 0.679->0.661 / 0.493->0.491 / 0.455->0.424 | 0.017 |
| olmo-2-7b | 0.799->0.826 / 0.678->0.720 / 0.653->0.686 | 0.034 |
| olmo-3-7b | 0.600->0.584 / 0.556->0.541 / 0.528->0.503 | 0.019 |
| qwen2-1.5b | 0.603->0.598 / 0.548->0.528 / 0.463->0.462 | 0.009 |
| qwen2.5-1.5b | 0.852->0.855 / 0.801->0.790 / 0.793->0.800 | 0.007 |
| qwen2.5-3b | 0.758->0.756 / 0.757->0.759 / 0.723->0.717 | 0.003 |
| qwen3-1.7b | 0.833->0.843 / 0.808->0.809 / 0.779->0.767 | 0.008 |
| qwen3-4b | 0.683->0.681 / 0.511->0.519 / 0.401->0.402 | 0.004 |
| smollm2-1.7b | 0.549->0.529 / 0.460->0.453 / 0.405->0.393 | 0.013 |
| smollm3-3b **(date in template)** | 0.427->0.405 / 0.195->0.171 / 0.171->0.137 | 0.026 |

Mean absolute change for the two date-template models: 0.015; for the other 14 models: 0.014. A date effect on scores would show as a larger change for the two models; it does not stand out from seed noise.

### Greedy trial 0, same day vs different day (the two date-template models)

| Model | Suite | D trial 0 started | D_RERUN trial 0 started | Local date | Byte-identical outputs |
|---|---|---|---|---|---|
| smollm3-3b | synthetic | Dec 10 04:56 | Dec 11 16:03 | different day | 23 of 300 (8%) |
| smollm3-3b | bfcl_simple | Dec 10 12:48 | Dec 11 18:53 | different day | 15 of 300 (5%) |
| smollm3-3b | bfcl_multiple | Dec 10 17:17 | Dec 11 21:42 | different day | 25 of 300 (8%) |
| granite-3.3-2b | synthetic | Dec 13 22:45 | Dec 14 03:27 | different day | 204 of 300 (68%) |
| granite-3.3-2b | bfcl_simple | Dec 13 23:06 | Dec 14 03:46 | different day | 223 of 300 (74%) |
| granite-3.3-2b | bfcl_multiple | Dec 14 01:51 | Dec 14 04:11 | same day | 300 of 300 (100%) |

Only granite-3.3-2b has a same-day pair (bfcl_multiple): 100% identical. Every different-day pair differs in some outputs, 68-74% identical for granite and 5-8% for smollm3 (whose outputs are long, so one changed token early makes the rest differ). This supports the date explanation; it is still an inference, because the rendered prompt itself is not stored.

## 5. Does smollm2's template insert the date? Different dates for old and new model?

No: the smollm2-1.7b header has no `strftime_now` (table in section 1). In D, smollm2 ran on Dec 9 and smollm3 on Dec 10, but only smollm3's prompt contains a date, so the two models were not compared under a shared date either way. granite-3.2-2b (no date) ran D on Dec 13 and granite-3.3-2b (date) on Dec 13-14. In the pre-registered comparison the new model's date therefore varies by condition and, for granite-3.3-2b D and smollm3-3b D_RERUN, within a condition.

## Files created

Scripts (`scripts/exploratory/`): `posthoc_A3b_template_dates.py`, `posthoc_A3b_report.py`.

Outputs (`analysis/exploratory/`): `POSTHOC_A3b_template_dates.md`, `POSTHOC_A3b_template_dates.json`.
