# PLANNING ONLY: a pre-registered confirmation round with new upgrade pairs

**Planning only, written 2026-11-29. Not a plan, not pre-registered, no results.**
- Nothing was run.
- The candidate checks use the public Hugging Face API (repo names only) and render each GGUF's embedded chat template locally. No model weights were downloaded and no model was called.
- Timing and power come from existing repo files.
- Everything marked *unverified* needs a check on the machine before it goes into a plan.

## 1. Candidate pairs

### Left out (every model used anywhere so far)

| Model | Where it was used |
|---|---|
| Mistral-7B-Instruct v0.1, v0.2, v0.3 | Main study, 2026-10-02 audit, pilots, all builds: itlwas, TheBloke v0.2, bartowski v0.3 incl. Q2_K |
| Qwen2-7B, Qwen2.5-7B, Qwen3-8B | Main study, audit (qwen25, qwen3 incl. think-long / nothink runs), pilots, Q2_K control |
| Llama-3-8B, Llama-3.1-8B | Main study, Q2_K control |
| Phi-3-mini-4k, Phi-3.5-mini, Phi-4-mini | Main study |
| Granite-3.0-8B, Granite-3.1-8B, Granite-3.2-8B | Main study, Q2_K control, granite thinking check |
| Gemma-2-2b, Gemma-3-4b | Main study |

- **Quantization variants:** all Q8_0 and Q2_K files of these models (F5 and controls).
- **How I checked:** every `models/...gguf` path in `configs/`, `results_v3/_generated_configs/`, `results_exploratory/` and `docs/model_manifest.md`, plus the `results/` audit and pilot folders. No other model appears.
- **Scope:** W3 and the controls used only these same models.

### How each candidate was checked

- **Exists:** a Q4_K_M `.gguf` file is in the named public repo; size from the API; repo not gated.
- **Arch in our llama.dll:** the GGUF's `general.architecture` string is compiled into our `llama.dll` (llama-cpp-python 0.3.35). This shows the architecture is known to our build, not that inference is correct.
- **Template renders:** the GGUF's embedded `tokenizer.chat_template` is rendered exactly as our runner does: `Jinja2ChatFormatter`, one user message carrying our shared JSON prompt, `add_generation_prompt=True`. The rendered text contains the prompt unchanged.
- **Thinking switch:** which template variable changes the rendered prompt, tested with `enable_thinking` and `thinking`, each true and false.
- **Parser:** our parser (default rule and the opt-in strict thinking policy) extracts the call from every output format these templates ask for:
  - plain JSON;
  - `<think>` + JSON;
  - Granite 3.3 `<think>` + `<response>`;
  - Granite 3.2 "Here is my thought process / response";
  - JSON in a code fence.

  All pass. D and R use our shared JSON-in-prompt format with no tool list, so no native tool-call format is involved.
- **Fits 8 GB:** largest file 5.2 GB. Granite-3.2-8B (4.94 GB) ran at n_ctx 4096 with 1024 output tokens (F1) on the laptop, with peak VRAM under 6.7 GiB (PLAN.md §4). Fit for the new files is expected by analogy, **unverified** (nothing loaded).

| Pair (older -> newer) | Source repo and Q4_K_M file (GB) | Arch / in our dll | Template renders | Newer is a thinking model? | Thinking-off switch (F2) |
|---|---|---|---|---|---|
| **qwen2.5-3b -> qwen3-4b** | `Qwen/Qwen2.5-3B-Instruct-GGUF` qwen2.5-3b-instruct-q4_k_m.gguf (2.10) -> `Qwen/Qwen3-4B-GGUF` Qwen3-4B-Q4_K_M.gguf (2.50) | qwen2, qwen3 / yes | yes | **yes, on by default** | `enable_thinking=false` changes the render (same switch as our F2 for Qwen3-8B) |
| **qwen2.5-1.5b -> qwen3-1.7b** | `Qwen/Qwen2.5-1.5B-Instruct-GGUF` (1.12) -> `unsloth/Qwen3-1.7B-GGUF` Qwen3-1.7B-Q4_K_M.gguf (1.11). The official Qwen repo has only Q8_0; bartowski also has Q4_K_M (1.28) | qwen2, qwen3 / yes | yes | **yes, on by default** | `enable_thinking=false` changes the render |
| **smollm2-1.7b -> smollm3-3b** | `bartowski/SmolLM2-1.7B-Instruct-GGUF` (1.06) -> `ggml-org/SmolLM3-3B-GGUF` SmolLM3-Q4_K_M.gguf (1.92) | llama, smollm3 / yes | yes | **yes, on by default** (the default render already contains the think instruction) | `enable_thinking=false` changes the render; the template also has `/no_think` |
| qwen3-4b -> qwen3-4b-instruct-2507 | `Qwen/Qwen3-4B-GGUF` (2.50) -> `unsloth/Qwen3-4B-Instruct-2507-GGUF` (2.50) | qwen3 / yes | yes | **no**: the *older* model thinks; the newer one is the non-thinking update | F2 would apply to the older model (`enable_thinking`) |
| qwen2-1.5b -> qwen2.5-1.5b | `Qwen/Qwen2-1.5B-Instruct-GGUF` (0.99) -> `Qwen/Qwen2.5-1.5B-Instruct-GGUF` (1.12) | qwen2 / yes | yes | no | not needed |
| granite-3.1-2b -> granite-3.2-2b | `bartowski/granite-3.1-2b-instruct-GGUF` (1.55) -> `bartowski/ibm-granite_granite-3.2-2b-instruct-GGUF` (1.55) | granite / yes | yes | optional, **off by default** (template variable `thinking`, as for Granite-3.2-8B) | default is already off |
| granite-3.2-2b -> granite-3.3-2b | -> `ibm-granite/granite-3.3-2b-instruct-GGUF` (1.55) | granite / yes | yes | optional, off by default (`thinking`; output in `<think>` / `<response>`) | default is already off |
| granite-3.3-8b -> granite-4.0-h-tiny | `ibm-granite/granite-3.3-8b-instruct-GGUF` (4.94) -> `ibm-granite/granite-4.0-h-tiny-GGUF` (4.23) | granite, granitehybrid / yes | yes | no | not needed. Hybrid Mamba/MoE architecture: inference **unverified** on our build |
| ministral-8b-2410 -> ministral-3-8b-2512 | `bartowski/Ministral-8B-Instruct-2410-GGUF` (4.91) -> `mistralai/Ministral-3-8B-Instruct-2512-GGUF` (5.20) | llama, mistral3 / yes | yes | no (the Instruct variant) | not needed |
| olmo-2-7b -> olmo-3-7b | `allenai/OLMo-2-1124-7B-Instruct-GGUF` (4.47) -> `bartowski/allenai_Olmo-3-7B-Instruct-GGUF` (4.47) | olmo2 / yes | yes | no (the Instruct variant) | not needed |
| gemma-3-1b -> gemma-3n-e2b | `bartowski/google_gemma-3-1b-it-GGUF` (0.81) -> `unsloth/gemma-3n-E2B-it-GGUF` (3.03) | gemma3, gemma3n / yes | yes | no | not needed. Size class changes (1B -> E2B) |
| falcon3-3b -> falcon-h1-3b | `tiiuae/Falcon3-3B-Instruct-GGUF` (2.01) -> `tiiuae/Falcon-H1-3B-Instruct-GGUF` (1.89) | llama, falcon-h1 / yes | yes | no | not needed. Hybrid architecture: inference **unverified** |

**Not checked or not usable:**
- No newer same-size successor was found for Llama-3.2-1B/3B, so no pair.
- Phi successors in the same line are reasoning variants of the already-used Phi-4-mini, so no pair.
- Gemma-2-9b -> Gemma-3-12b is not checked: a 12B Q4_K_M file is about 7 GB, which is unlikely to fit with context.

**Before any run:**
- load each GGUF once (vocab and one short generation) to confirm inference and VRAM;
- confirm stop tokens.

The 0.4% cut-off result for Granite-3.2-8B with thinking on shows that a thinking switch alone does not predict the hazard; only an observed cut-off share does.

## 2. Run time per pair

**Basis:** measured laptop times per trial per suite (100 tasks, 3 conditions) from `results_v3/phase2_laptop_progress.log` (436 runs). Each new model is mapped to a measured size class:

| Class | Basis | D | F1 | R | Rerun |
|---|---|---|---|---|---|
| ~1-3B | gemma2_2b | 1.5 | 1.6 | 8.2 | 1.9 |
| 3-5B | phi3_mini, phi4_mini, gemma3_4b | 2.3 | 2.4 | 5.9 | 2.7 |
| 7-8B | the ten 7-8B models | 3.6 | 4.1 | 5.5 | 4.1 |

Times in minutes. For the thinking models the basis is qwen3-8B (D 25.1, F1 38.1, R 25.4, rerun 27.1, F2 3.6), scaled by **0.6 (4B), 0.55 (3B) and 0.45 (1.7B)**. The scaling is an assumption, not a measurement; treat the thinking-pair times as **±50%**.

**Run design per pair:**
- both models;
- arms D, R, F1 and one D rerun arm, plus F2 for a thinking model;
- 10 trials, 3 suites, 100 tasks;
- stress conditions only (baseline dropped: a factor of 2/3; keeping the baseline adds about 50%).

**Kaggle 2xT4:** wall time = laptop x 1.6 (per-GPU slowdown measured in Phase 2) / 2 GPUs. Kaggle's session and quota limits are not in any repo file and are **unverified**.

| Pair | Laptop h | Kaggle 2xT4 wall h | Laptop h without R | Laptop h with 5 trials |
|---|---|---|---|---|
| qwen2.5-3b -> qwen3-4b (thinking) | 28.3 | 22.6 | 21.2 | 14.1 |
| smollm2-1.7b -> smollm3-3b (thinking) | 26.3 | 21.0 | 18.9 | 13.1 |
| qwen2.5-1.5b -> qwen3-1.7b (thinking) | 22.3 | 17.8 | 15.8 | 11.1 |
| qwen3-4b -> qwen3-4b-instruct-2507 (thinking removed) | 28.3 | 22.6 | 21.2 | 14.1 |
| qwen2-1.5b -> qwen2.5-1.5b | 8.8 | 7.0 | 3.3 | 4.4 |
| granite-3.1-2b -> granite-3.2-2b | 8.8 | 7.0 | 3.3 | 4.4 |
| granite-3.2-2b -> granite-3.3-2b | 8.8 | 7.0 | 3.3 | 4.4 |
| gemma-3-1b -> gemma-3n-e2b | 8.8 | 7.1 | 4.1 | 4.4 |
| falcon3-3b -> falcon-h1-3b | 8.9 | 7.1 | 4.9 | 4.4 |
| ministral-8b-2410 -> ministral-3-8b | 11.5 | 9.2 | 7.9 | 5.8 |
| olmo-2-7b -> olmo-3-7b | 11.5 | 9.2 | 7.9 | 5.8 |
| granite-3.3-8b -> granite-4.0-h-tiny | 11.5 | 9.2 | 7.9 | 5.8 |

- **Pairs in a chain share runs:** granite 3.1 -> 3.2 -> 3.3 (2B) shares granite-3.2-2b; qwen2 -> qwen2.5 -> qwen3 (1.5-1.7B) shares qwen2.5-1.5b. A shared model is run once, saving about 4.4 h per shared small model.
- **R is the expensive arm for small models** (the generic-JSON grammar is slow for them: 8.2 min vs 1.5 for D per trial and suite).
- **Same-hardware rule:** each pair must run entirely on one machine.

## 3. Power from existing per-pair data

**(a) Non-thinking pairs: flip rate above rerun noise.**

The new round's factors for these pairs are R and F1. In the existing data without qwen25 -> qwen3 (27 decisions):

| | Decisions with a different label from D |
|---|---|
| F1 | 0 of 27 |
| R | 3 of 27 (11.1%) |
| Rerun noise, D vs D_AA2 | 2 of 27 (7.4%) |
| Pseudo-A/A noise (`EXPLORATORY_pseudo_aa.md`) | about 11-12% |

The observed excess is therefore about 0 (F1) to +4 points (R).

Decisions needed to detect an excess flip rate over a noise rate p0 (one-sided exact binomial test, alpha 0.05, power 0.8):

| Excess to detect | p0 = 6.7% (rerun) | p0 = 11.1% (pseudo-A/A) | Pairs, at 3 decisions per pair (optimistic: treats a pair's suites as independent) |
|---|---|---|---|
| +5 pts | 200 | 291 | 67-97 |
| +10 pts | 60 | 84 | 20-28 |
| +15 pts | 30 | 42 | 10-14 |
| +20 pts | 20 | 24 | 7-8 |

- The existing data point to an excess near 0. Even an excess of 10 points needs 20-28 new non-thinking pairs, more than exist as candidates.
- So a confirmation round **cannot be powered to show a non-thinking flip rate above noise**.
- What it can do is tighten an upper bound. The current 95% upper bound for F1 without qwen25 -> qwen3 is -3.7 pts (`EXPLORATORY_equivalence_bounds.md`).

**(b) The thinking-model pattern (harmful under D at 256 tokens, flipped by F1 or F2).**

- **Per pair this is a large effect.** In qwen25 -> qwen3 the D stress diffs were -0.11, -0.35 and -0.48 with cut-off shares of 20-57%, against a minimum detectable change of about 0.06-0.07 per decision (S6).
- **If a new thinking model is cut off this often, each of its 3 decisions is detected almost surely.** If it is cut off rarely (Granite-3.2-8B thinking on: 0.4%), the pattern does not occur. Per pair, the question is therefore the cut-off share, not statistical power.
- **Generalising across pairs:**
  - If all k new thinking pairs show the pattern, the one-sided 95% lower bound on the share of thinking pairs that show it is 0.05^(1/k): k = 3 gives 0.37, k = 5 gives 0.55.
  - Three thinking pairs can show the pattern is not unique to Qwen3-8B. They cannot show it is typical.
- **There are only three thinking-by-default candidates, and two are Qwen3** (4B, 1.7B). Only SmolLM3 is a different family.

## 4. More tasks for a detectable change of about 0.04

MDE scales with 1/sqrt(units). From S6, MDE at 80% power with 10 trials and 100 tasks:
- synthetic 0.058 (task level) or 0.067 (its 54 distinct prompts);
- bfcl_simple 0.066;
- bfcl_multiple 0.066.

| Suite | Units needed for MDE about 0.04 | Available eligible units under the current filters | Unused by any of our runs |
|---|---|---|---|
| synthetic | 210 tasks (153 distinct prompts) | 100 tasks, 54 distinct prompts; the generator cannot make new distinct prompts (PLAN_PHASE2 W3) | 0 |
| bfcl_simple | 269 | 191 eligible of 400 in `BFCL_v4_simple_python.json` (recomputed here, matches W3) | 0 (100 main + 91 W3) |
| bfcl_multiple | 273 | 112 eligible of 200 at the 3500-character budget | at most 3 (109 used) |

**There are not enough unused tasks.**
- Under the current filters every eligible BFCL item is already used, and synthetic cannot be extended.
- Other BFCL files would be new suites, not extensions. Their eligibility under the same filters, counted here in memory:
  - `BFCL_v4_live_simple.json`: 20 of 258;
  - `BFCL_v4_live_multiple.json`: 140 of 1053 (before de-duplication).
  
  They come from a different distribution (user-contributed "live" queries) and could not be pooled with the existing suites.
- For **new models** every task is unseen in our runs anyway. Reusing the existing 100-task suites keeps the round comparable with the main study, at the main study's MDE (about 0.06-0.07).
- Whether any public BFCL item is in a model's training data cannot be checked.

## Plain-words summary

**Time available.**
- From now to 10 December the laptop has about 11 days, about 260 runner-hours if it never stops.
- The plan, configs and a one-off load test for every new GGUF must come first, so about 180-200 runner-hours is realistic with one runner at a time.
- Kaggle adds capacity, but its quota is unverified here.

**Best set:**
1. **The three thinking pairs, on the laptop first** (longest and least certain times; about 77 h, ±50%):
   - qwen2.5-3b -> qwen3-4b;
   - smollm2-1.7b -> smollm3-3b;
   - qwen2.5-1.5b -> qwen3-1.7b.

   They test the one finding the data can actually confirm: thinking models cut off at 256 tokens look harmful, and F1/F2 undo it. Each pair is a near-certain detection *if* the model is cut off often; the round's real question is whether they are.
2. **The 7-8B non-thinking pairs on Kaggle** (about 9 h each there; one pair per machine):
   - ministral-8b-2410 -> ministral-3-8b;
   - olmo-2-7b -> olmo-3-7b;
   - granite-3.3-8b -> granite-4.0-h-tiny (only if a load test confirms the hybrid architecture works).
3. **The small non-thinking pairs on the laptop after the thinking pairs** (about 9 h each, less in chains):
   - qwen2-1.5b -> qwen2.5-1.5b (shares qwen2.5-1.5b with the thinking chain);
   - granite-3.1-2b -> 3.2-2b -> 3.3-2b;
   - falcon3-3b -> falcon-h1-3b if time remains.

**What this round can and cannot show:**
- It **can** check whether the thinking-model hazard appears in other thinking models, and tighten the upper bound on non-thinking flip rates.
- It **cannot** be powered to show that non-thinking upgrades flip above rerun noise: about 20-30 new pairs would be needed even for a 10-point excess.
- It **cannot** reach an MDE of 0.04, because there are no unused eligible tasks.
- Dropping R saves the most time for small models. Going to 5 trials roughly halves every pair, but weakens the per-decision gates.

## Load test results (feasibility checks, not results; run 2026-12-01)

**What was checked.**
- **Script:** `scripts/exploratory/confirm_round_load_test.py`; records in `analysis/exploratory/FEASIBILITY_load_tests.json`.
- **Downloads:** each GGUF was downloaded into `models/<family>/`. Its SHA-256 matched the SHA-256 Hugging Face publishes for the file, for every model. The file was deleted after its test (only 12-22 GB of disk was free); the record keeps repo, file and SHA-256.
- **Setup:** each model was loaded with our llama.cpp client exactly as in the study:
  - native chat template, n_ctx 4096, all layers on the GPU;
  - max_tokens 1024 (the F1 budget), greedy, seed 1234;
  - one model at a time, each in a fresh process.
- **Prompt:** ONE made-up prompt in the study's prompt format: a fake `get_time(city)` tool and "What time is it in Paris?". It is not from any suite.
- **Recorded:**
  - peak GPU memory (nvidia-smi, every 0.2 s), both absolute and above the desktop baseline;
  - whether our parser finds a correct `get_time` call with city Paris, under the main rule and the strict thinking rule;
  - generated tokens and tokens per second.
- **Not measured:** nothing about cut-off rates on real tasks.

| Model | GGUF source (file SHA-256, first 12) | Peak GPU MiB (above baseline) | Fits 8 GB | Correct call | Tokens / tok/s |
|---|---|---|---|---|---|
| qwen2-1.5b | Qwen/Qwen2-1.5B-Instruct-GGUF (f521a15453fd) | 1787 (1535) | yes | yes | 16 / 15.6 |
| qwen2.5-1.5b | Qwen/Qwen2.5-1.5B-Instruct-GGUF (6a1a2eb6d156) | 1631 (1463) | yes | yes | 16 / 58.4 |
| qwen3-1.7b, thinking on | unsloth/Qwen3-1.7B-GGUF (b139949c5bd7) | 2098 (1915) | yes | yes | 20 / 67.0 |
| qwen3-1.7b, thinking off | same | 2103 (1922) | yes | yes | 16 / 60.8 |
| qwen2.5-3b | Qwen/Qwen2.5-3B-Instruct-GGUF (626b4a6678b8) | 2687 (2401) | yes | yes | 16 / 43.3 |
| qwen3-4b, thinking on | Qwen/Qwen3-4B-GGUF (7485fe6f11af) | 3619 (3420) | yes | yes | 111 / 62.0 |
| qwen3-4b, thinking off | same | 3609 (3350) | yes | yes | 16 / 40.3 |
| smollm2-1.7b | bartowski/SmolLM2-1.7B-Instruct-GGUF (77665ea48159) | 2395 (2178) | yes | yes | 18 / 66.9 |
| smollm3-3b, thinking on | ggml-org/SmolLM3-3B-GGUF (8334b850b7bd) | 2679 (2547) | yes | yes | 260 / 78.0 |
| smollm3-3b, thinking off | same | 2632 (2443) | yes | yes | 16 / 44.6 |
| granite-3.1-2b | bartowski/granite-3.1-2b-instruct-GGUF (774269c82fde) | 2349 (2202) | yes | yes | 27 / 61.2 |
| granite-3.2-2b | bartowski/ibm-granite_granite-3.2-2b-instruct-GGUF (e1b915b0849b) | 2384 (2195) | yes | yes | 27 / 63.0 |
| granite-3.3-2b | ibm-granite/granite-3.3-2b-instruct-GGUF (ac71e9e32c0b) | 3499 (2198) | yes | yes | 18 / 13.6 |
| falcon3-3b | tiiuae/Falcon3-3B-Instruct-GGUF (ac9bc2edb58a) | 3740 (2416) | yes | yes | 21 / 16.5 |
| falcon-h1-3b (hybrid) | tiiuae/Falcon-H1-3B-Instruct-GGUF (1926265eab19) | 3520 (2190) | yes | yes | 23 / 23.0 |
| ministral-8b-2410 | bartowski/Ministral-8B-Instruct-2410-GGUF (bbe8d91c1964) | 5451 (5390) | yes | yes | 16 / 19.7 |
| **ministral-3-8b-2512** | mistralai/Ministral-3-8B-Instruct-2512-GGUF (33e7a72cf5e6) | n/a | **does not load** | n/a | n/a |
| olmo-2-7b | allenai/OLMo-2-1124-7B-Instruct-GGUF (e08112e5f84a) | 6629 (6518) | yes | yes | 16 / 30.6 |
| olmo-3-7b | bartowski/allenai_Olmo-3-7B-Instruct-GGUF (f20a42d5d72d) | 6642 (6541) | yes | yes | 16 / 17.5 |
| minicpm4-8b | openbmb/MiniCPM4-8B-GGUF (80b99ec4ceac) | 5222 (5123) | yes | yes | 31 / 34.4 |
| minicpm4.1-8b, thinking on | openbmb/MiniCPM4.1-8B-GGUF (9d2ffb9145bf) | 5222 (5123) | yes | yes | 27 / 33.7 |
| minicpm4.1-8b, thinking off | same | 5224 (5125) | yes | yes | 18 / 28.5 |

Full SHA-256 values are in the JSON file.

**Reading the table:**
- **Fit:** every model that loads fits in 8 GB. The largest is OLMo-2/3-7B at about 6.5 GB above the desktop baseline; the card has 8,188 MiB.
- **Ministral-3-8B-2512 does not load** with the study's llama-cpp-python 0.3.35. llama.cpp's model loader fails ("Failed to load model from file"), although the architecture name `mistral3` is in the library. That pair is dropped unless llama.cpp is upgraded, which would change the study's setup.
- **Tokens per second is only meaningful for the two long outputs** (Qwen3-4B thinking on: 62 tok/s; SmolLM3-3B thinking on: 78 tok/s). For the 16-30-token outputs, prompt processing and start-up dominate the 0.3-1.3 s timing.

**Thinking switch (four thinking models).**
- **Thinking on** = the template default; **thinking off** = `model.thinking: off`, which our client passes as `enable_thinking=false`.
- **Qwen3-4B and SmolLM3-3B:** the switch clearly works. With thinking on they wrote 111 and 260 tokens of reasoning inside `<think>`; with thinking off, no think block. Both modes give the correct call.
- **Qwen3-1.7B and MiniCPM4.1-8B:** with thinking on, they emit an empty `<think></think>` block (they chose not to reason on this trivial question); with thinking off, no think block. The switch changes the mode, but this one easy prompt cannot show that thinking-on produces real reasoning for these two.
- The script's automatic `thinking_switch_works` flag required non-empty reasoning and therefore reads false for these two. That flag is too strict for a one-prompt check; the two facts above are what the data show.

**Second search for a thinking-by-default family other than Qwen and SmolLM** (Hugging Face API and template rendering only):

| Candidate | Q4_K_M GGUF | Thinking by default? | Thinking-off switch our runner can use | Older non-thinking predecessor | Usable? |
|---|---|---|---|---|---|
| **openbmb MiniCPM4.1-8B** | openbmb/MiniCPM4.1-8B-GGUF (4.97 GB) | **yes** (setting `enable_thinking=false` changes the rendered prompt) | **yes** (`enable_thinking`) | **MiniCPM4-8B** (openbmb/MiniCPM4-8B-GGUF, 4.97 GB; no thinking support in its template) | **yes: load-tested above, both fit, both correct, switch changes the mode** |
| tencent Hunyuan-4B / 7B-Instruct | bartowski (2.61 / 4.62 GB) | yes | yes (`enable_thinking`) | none of similar size found | no predecessor |
| NVIDIA Nemotron-Nano-9B-v2 | bartowski (6.53 GB) | yes | only via a `/no_think` system-prompt text, which our runner does not send | (Llama-3.1-Nemotron-Nano-8B-v1 is non-thinking by default) | not without a runner change |
| LG EXAONE-4.0-1.2B | LGAI-EXAONE (0.81 GB) | no (off by default) | n/a | EXAONE-3.5-2.4B | not a thinking-by-default model |
| OLMo-3-7B-Think, Ministral-3-8B-Reasoning | bartowski / mistralai | always thinking | no switch | n/a | no switch for F2 (and Ministral-3 does not load) |

**So the thinking pairs from three families are:**
- Qwen: qwen2.5-3b -> qwen3-4b and qwen2.5-1.5b -> qwen3-1.7b;
- SmolLM: smollm2-1.7b -> smollm3-3b;
- MiniCPM: minicpm4-8b -> minicpm4.1-8b.

## Updated time estimate: D, F1, F2 (thinking pairs only) and a D rerun arm, no R, 10 trials

**Basis (same as section 2):**
- measured laptop minutes per trial and suite from `results_v3/phase2_laptop_progress.log`, by size class;
- thinking models scaled from Qwen3-8B (D 25.1, F1 38.1, rerun 27.1, F2 3.6 min) by 0.45 (1.7B), 0.55 (3B), 0.6 (4B) and 1.0 (MiniCPM4.1-8B, same size);
- stress conditions only;
- Kaggle 2xT4 = laptop x 0.8.

Thinking-pair times remain the least certain, ±50%. The load test's tok/s for Qwen3-4B (62) and SmolLM3-3B (78) is consistent with them being faster than Qwen3-8B, but there was no like-for-like Qwen3-8B measurement.

| Pair | Laptop h | Kaggle 2xT4 h |
|---|---|---|
| qwen2.5-3b -> qwen3-4b (thinking) | 21.2 | 17.0 |
| smollm2-1.7b -> smollm3-3b (thinking) | 18.9 | 15.1 |
| qwen2.5-1.5b -> qwen3-1.7b (thinking) | 15.8 | 12.6 |
| minicpm4-8b -> minicpm4.1-8b (thinking) | 35.2 | 28.2 |
| qwen2-1.5b -> qwen2.5-1.5b | 3.3 | 2.7 |
| granite-3.1-2b -> granite-3.2-2b | 3.3 | 2.7 |
| granite-3.2-2b -> granite-3.3-2b | 3.3 | 2.7 |
| falcon3-3b -> falcon-h1-3b | 4.9 | 3.9 |
| olmo-2-7b -> olmo-3-7b | 7.9 | 6.3 |
| **All 9 pairs, shared models counted once** | **110.6** | about 88 |

**Without R the round fits:** all nine pairs take about 111 laptop hours with one runner. That leaves room before 10 December for a re-run of a failed model, or for moving the MiniCPM pair (the longest, about 35 h) to Kaggle.
