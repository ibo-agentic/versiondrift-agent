**EXPLORATORY / POST HOC. Not pre-registered. This plan is written and committed BEFORE any run; the design, the settings and the decision rule below are fixed. Nothing has been run (no GPU, no download of the full-precision weights).**

# Full-precision check: is the Qwen3 flip a llama.cpp / 4-bit artifact?

## Question

In the llama.cpp (Q4_K_M GGUF) confirmation round, upgrading Qwen2.5-3B-Instruct to Qwen3-4B is harmful under protocol D (256 output tokens, thinking at its default) and not harmful under F2 (thinking off). Does the same happen with the **official fp16 Hugging Face weights** in a different inference engine?

Pair: `Qwen/Qwen2.5-3B-Instruct` -> `Qwen/Qwen3-4B`. This is the confirmation round's pair `qwen2.5-3b -> qwen3-4b`, not the main study's 7B/8B pair (`qwen25 -> qwen3`), so the llama.cpp numbers to compare with exist for the same 100 tasks (`results_confirm`).

## Design (fixed)

| Item | Setting |
|---|---|
| Models | `Qwen/Qwen2.5-3B-Instruct`, `Qwen/Qwen3-4B`, official Hugging Face weights, **fp16** (the Kaggle T4 has no bf16) |
| Engine | **Hugging Face transformers**, one sequence at a time (batch size 1, no padding), SDPA attention. vLLM is not used (see "Engine choice") |
| Suite | `bfcl_simple` only: the same 100 tasks (`data/bfcl_tasks.jsonl`), same prompts, same tool schemas, same drifts and faults |
| Conditions in a run | baseline, schema_drift, fault_reporting (as in the main study); verdicts use the two stress conditions |
| Protocols | **D**: 256 output tokens, thinking at the template default. **F2**: as D with thinking off (Qwen3's `enable_thinking=False`); only the new model has an F2 run, the old model's F2 is its D (as in the main study and the confirmation round) |
| Trials | 3 per model x condition: trial 0 greedy (temperature 0.0), trials 1-2 sampled (temperature 0.7); trial seeds 1234, 1235, 1236 (the same as trials 0-2 of the confirmation round); run seed 1234 |
| Units | 9 = {D x Qwen2.5-3B, D x Qwen3-4B, F2 x Qwen3-4B} x 3 trials; each unit = 100 tasks x 3 conditions = 300 records |
| Code reused unchanged | `upgradecanary.runner.run` (prompt building, perturbations, parsing, `evaluate`, `_safe_execute`), `vdanalysis.stats.compare`, `vdanalysis.phase2.merge.merge_parts`. Only the model client is new (`scripts/exploratory/fullprec/`) |

### Settings matched to the llama.cpp runs (exact list)

The unit configs equal the stored confirmation configs (`results_confirm/_generated_configs/*.yaml`) key by key except `model.provider`, `model.path`, `model.n_gpu_layers` (llama.cpp only) and the added `model.hf_id`, `model.dtype` (checked by `tests/test_fullprec.py`).

- `prompt_format: shared` (no tool template, no tools list), `constrained_decoding: off`, `chat_wrapping: native`: one user turn rendered with the model's own chat template, generation prompt added; no system message (so Qwen2.5's built-in default system prompt applies, as in the GGUF).
- `max_tokens: 256`, `n_ctx: 4096` (same prompt-plus-output budget check as `LlamaCppClient`), `thinking: default` (D) or `off` (F2), `strict_baseline_args: true`, perturbations: schema_drift {field_rename, field_drop, type_mutation, unexpected_field, enum_drift}, fault_reporting {timeout, tool_exception, empty_result, partial_result}, no runtime faults.
- Sampling when temperature > 0: `top_k 40`, `top_p 0.95`, `min_p 0.05`, `repeat_penalty 1.0`, temperature 0.7, applied **in llama.cpp's order** (top_k, top_p, min_p, then temperature; `scripts/exploratory/fullprec/sampling.py`, from `llama.py:704-790` of llama-cpp-python 0.3.35). Hugging Face's own order differs (temperature first), so it is not used. The generation-config defaults that ship with the models (Qwen2.5: `repetition_penalty 1.05`, `top_k 20`, `top_p 0.8`; Qwen3: `temperature 0.6`, `top_k 20`, `top_p 0.95`) are overridden and never apply.
- Greedy trial: argmax. Stop on the model's end tokens (`<|im_end|>`, `<|endoftext|>`), which are not part of the returned text; `truncated` = 256 tokens reached without a stop token (as `finish_reason == "length"`).
- The sampler is re-seeded from the trial seed at the start of every request (`torch.manual_seed`), the same rule as llama-cpp-python's per-request `set_seed`.

### Checks already done locally (no GPU)

- **Chat template parity:** the Hugging Face template text differs from the GGUF-embedded text (Qwen2.5: escaping in the unused tools part; Qwen3: a different but equivalent loop for the last user turn), so rendering was compared directly: all 300 stored prompts x 3 variants (Qwen2.5 default, Qwen3 default, Qwen3 `enable_thinking=False`) = **900 renderings, 0 differ** (SHA-256 against the GGUF template rendered by llama-cpp-python's own formatter). The Kaggle notebook repeats this check before generating anything.
- **Tokenisation parity:** 180 rendered prompts (60 per variant) tokenised by llama.cpp (GGUF vocabulary, `special=True`) and by the Hugging Face tokenizer give identical token ids (0 differ). Neither adds a BOS token.
- **Prompt identity:** the runner builds the same 300 prompts as the llama.cpp runs (SHA-256, tested); the importer re-checks every stored prompt hash.
- **Tests (no GPU):** 22 tests that run without torch (fake backend through the unchanged runner, the sampler chain, the client settings, resume/quarantine, archive contents, export/import checksums and the decision rule) plus one more that builds a tiny random Qwen2 model with the real tokenizer and runs the Hugging Face glue code on CPU (skipped where torch is not installed; it passed in a scratch environment with torch 2.15 / transformers 5.27).

## Decision rule (fixed before any run)

Upgrade stress difference = new minus old, the equal-weight mean of the schema_drift and fault_reporting paired mean differences (`vdanalysis.stats.compare`, all 3 trials), rounded to 9 decimals.

- **The flip REPRODUCES** iff the stress difference is **below -0.05 under D** (Qwen2.5-3B D -> Qwen3-4B D) **and not below -0.05 under F2** (Qwen2.5-3B D -> Qwen3-4B thinking off).
- **Anything else = DOES NOT REPRODUCE** (D not below -0.05; or F2 also below -0.05). A value of exactly -0.05 is "not below".

Always reported next to the verdict: the **truncation rate under D for each model** (share of outputs that hit 256 tokens; all conditions and stress conditions only) and under F2 for Qwen3-4B. Reported for comparison only (not part of the rule): the same numbers from the llama.cpp confirmation round on trials 0-2 and on all 10 trials; and the prompt-hash check.

Reference values from the stored llama.cpp data (already known, not run): trials 0-2: D **-0.232**, F2 **+0.133** (reproduces); all 10 trials: D -0.246, F2 +0.125; single-trial D values range from -0.20 to -0.29, F2 from +0.10 to +0.145. Qwen3-4B truncation under D: 33.7% of outputs (40.5% of stress outputs) on trials 0-2. So the llama.cpp data satisfy the rule by a wide margin on the same 3 trials, and 3 trials are enough to tell a flip of this size from no flip.

### How the result will be read (stated in advance)

- *Reproduces*: the Qwen2.5-3B -> Qwen3-4B flip is not specific to llama.cpp or 4-bit quantisation for this pair, suite and protocol.
- *Does not reproduce*: reported plainly as that. Which of the two conditions failed, and the truncation rates, are shown; no further explanation is claimed beyond what those numbers show. A D difference close to -0.05 is a boundary case and is flagged as such.
- This is one pair, one suite, 3 trials, fp16 on one engine. It is not a confidence statement, and it does not test the other 8 pairs or the 7B/8B main-study pair.

## Engine choice: Hugging Face transformers, not vLLM

vLLM was not chosen because it cannot be shown to run here without a GPU run: its Kaggle T4 (compute capability 7.5, no bf16, no FlashAttention 2) support depends on the version and attention backend, it needs a pip install that can replace Kaggle's own torch (which could break the session), and I have no way to test that before approval. The workload is small (9 units, about 2,700 generations of at most 256 tokens), so vLLM's speed is not needed, and transformers' reference modelling code in fp16 is the more direct "full-precision reference". If you prefer vLLM, say so; it would need a one-session preflight on the T4 first.

## Known differences that remain (cannot be removed)

1. Different arithmetic: fp16 weights and activations in PyTorch vs Q4_K_M in llama.cpp. That is the thing being tested.
2. Different random streams: torch vs llama.cpp's RNG, so sampled outputs cannot match item by item even with equal seeds; only distributions and verdicts are comparable. The greedy trial is deterministic and comparable in kind, not byte for byte.
3. fp16 on a T4 for a model trained in bf16 (Qwen3): overflow or NaN logits are possible. The code stops with an error on any non-finite logit (the unit then fails visibly rather than writing garbage); if that happens the check is reported as "could not be run in fp16", not as a result.
4. The Kaggle image's transformers/torch versions are recorded in the export (`ENV.json`, `run_manifest.json`); results were tested here on a different version.
5. Outputs are decoded with `skip_special_tokens=True` (as llama.cpp's detokenize drops control tokens); `<think>` tags are ordinary text in both.

## Time and quota estimate (assumptions, nothing measured)

Basis: generated tokens of the stored llama.cpp outputs for the same units (trials 0-2, counted with the GGUF vocabulary, capped at 256) and a T4 decode speed of 40-65% of the memory-bandwidth ceiling (320 GB/s over fp16 weights of 3.1 B / 4.0 B parameters, i.e. about 21-34 and 16-26 tokens per second), plus 0.15 s prefill per request. Per cell (900 requests): Qwen2.5-3B D 27.6 tokens on average, **0.24-0.37 h**; Qwen3-4B D 205.5 tokens on average (33.7% hit the limit), **2.0-3.3 h**; Qwen3-4B F2 28.8 tokens, **0.32-0.49 h**. Model downloads (6.2 and 8.0 GB) about 4-5 minutes each (guess).

| Lane (one T4 each) | Work | Wall time |
|---|---|---|
| gpu0 | Qwen3-4B D, trials 0-1 | 1.4-2.3 h |
| gpu1 | Qwen2.5-3B D (3 trials), Qwen3-4B D trial 2, Qwen3-4B F2 (3 trials) | 1.4-2.1 h |

With the preflight (template check, 2-task smoke test of each model, about 20-30 minutes) one session is about **2-3 hours** on T4 x2 (about 4-5.5 hours if only one T4 is available and the lanes run in turn). Kaggle's free tier is documented as about 30 GPU hours per week with sessions of at most 12 hours; the check needs well under a tenth of the session limit and, if hours are counted per session, about a tenth of the weekly quota (if counted per GPU, at most twice that). I have not verified how Kaggle counts T4 x2 sessions, and the weekly quota status of your account is unknown to me.

## Files

Code (new): `scripts/exploratory/fullprec/` (`plan.py`, `sampling.py`, `client.py`, `hf_backend.py`, `run_lane.py`, `check_templates.py`, `analyze_fullprec.py`, `import_results.py`, `make_archive.py`, `build_references.py`, `estimate.py`, `references.json`, `estimate.json`), `tests/test_fullprec.py`, `kaggle/exploratory/make_fullprec_notebook.py`, `kaggle/exploratory/fullprec.ipynb`. Outputs (after approval and a run): `results_exploratory/fullprec/`, `analysis/exploratory/FULLPREC_results.md` / `.json`.

## Steps for you (nothing here has been done)

1. Commit this plan and the new files. (The code archive refuses to build from uncommitted files.)
2. Build the archive: `python -m scripts.exploratory.fullprec.make_archive` (writes `C:\kx\fullprec_repo.zip`, about 0.3 MB, plus the commit hash inside).
3. On Kaggle: Datasets -> New Dataset -> upload `fullprec_repo.zip`, Private. New Notebook -> File -> Import Notebook -> `kaggle/exploratory/fullprec.ipynb`. Settings: Accelerator **GPU T4 x2**, Internet **On**. Add Input -> your dataset. Save Version -> Save & Run All (Commit).
4. The notebook stops by itself with an error message if the template check or the smoke test fails. When it ends, the last cell prints `9 of 9 units complete`. Open the finished version -> Output -> download `fullprec_results.zip`.
5. On the laptop: `python -m scripts.exploratory.fullprec.import_results <path>\fullprec_results.zip` (dry run, checks checksums, 9 complete units, prompt hashes), then again with `--apply`; then `python -m scripts.exploratory.fullprec.analyze_fullprec` writes `analysis/exploratory/FULLPREC_results.md`. Back up `results_exploratory/fullprec` to OneDrive as usual.
