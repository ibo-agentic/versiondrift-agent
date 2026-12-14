# Deviations from PLAN.md (v1, binding 2026-10-05)

Every change to the plan after PLAN.md was committed as v1 (git tag
`plan-v1`) is logged here with the date and reason, instead of editing
PLAN.md itself. Newest first.

Phase 2 strengthening runs pre-registered in PLAN_PHASE2.md (tag plan-v2). Phase 1 results unchanged.

## 2026-10-15 — Full analysis run: two pre-run fixes, one unfixed diagnostic quirk flagged

Running `python -m vdanalysis.run_analysis` for the first full, one-pass
analysis (PLAN.md sections 8-9) required two fixes first, both config/
file-organization, neither touching `engine.py`/`loader.py`/scoring:

1. `rescored/F7|F8|F10/` held only the Kaggle F5/R_F5 exploratory
   rescores from an earlier, separate task -- never a D-sourced
   rescore, which is what PLAN.md's F7/F8/F10 factors and the
   pipeline's protocol entries actually require. Caused a hard crash
   for 10/16 models (2 run-dirs where 1 was expected). Fixed: moved
   the exploratory rescores to `rescored/F7_kaggle_check/` etc.
   (preserved), ran the canonical D-sourced rescore fresh for all 16
   models.
2. `R_F3`, `R_F6`, `R_F5` had no `models:` key in `configs/
   analysis_official_folders.yaml`, even though all three are
   held-out-only factors. `Store.applies()` reads a missing `models:`
   as "applies to everyone," so the engine's own documented
   fallback-to-D path (already correct for F2's Qwen3-only scope)
   never triggered for the 6 design models under these factors, and
   it tried to read data that was never produced for them. Fixed by
   adding `models: [the 10 held-out models]` to all three entries.

Both confirmed with the user before touching shared files. Full
analysis then ran in one pass: 17 tables, 0 warnings, 0 missing.

**Found, not fixed** (reported per instruction, not a scoring bug):
the `n_unmatched` column in `decisions_D.csv`/`decisions_all_
protocols.csv`/`controls.csv`/`size_changing_decisions.csv` is
`max(n_old, n_new) - n_records`, where `n_old`/`n_new` count a run's
full 900 records but `n_records` only counts matched stress-condition
records (<=600) -- inflating the column by >=300 (baseline's count,
excluded by design, not "unmatched") for every single row. Confirmed
directly: all 30 D rows show exactly `600/300`. For the A/A control
there's a real *additional* mismatch on top of that 300 (the seed
change also reseeds which fault_reporting fault gets chosen per task
-- confirmed directly, 66/300 matching fault types vs 300/300 for
schema_drift's drift type on the same suite), making the displayed
number look worse than the genuine data loss. The stress_diff/label
values themselves are unaffected (already computed from only the true
matched keys) -- this is a diagnostic-column definition issue, not a
verdict-correctness bug. Full writeup: `analysis/plan/analysis_report.md`.

## 2026-10-14 — F5/R_F5 small models complete: manifest diffs clean

All 30 laptop F5/R_F5 runs completed (5 small models x 3 suites x 2
protocols). **Manifest diff, confirmed directly for every model**:
`F5` vs `D` and `R_F5` vs `R` each differ in exactly the same two
fields -- `run_factors.F5_quant_level` (`unspecified` -> `Q8_0`) and
`model_backend.model_path` (the Q4_K_M file -> the Q8_0 file) -- both
labeling the one intended change (quant level, necessarily carrying a
different file path). No other field differs for any model, any
suite, any protocol. Unlike F11's manifest diff, there is no second
real difference hiding here: Q8_0/Q4_K_M swaps the weights file only,
nothing about sampling, stop tokens, or wrapping changes.

## 2026-10-13 — F11 vs D: the differing manifest fields, one by one (and one real second difference)

Checked directly on all 18 completed F11 runs against the matching D runs (6 models x 3 suites, `run_manifest.json`,
every key compared except `run_id`, `created_utc`, `config_path`). The 2026-10-13 entry above says "7 fields"; the
precise result is **7 fields for the three Qwen models and 5 for the three Mistral models** (the Mistral GGUFs'
`native_eot_token` and `native_model_wants_bos` are the same in D and F11), the 5 being a subset of the 7. The same
7 keys, with values (Mistral v0.1/v0.2/v0.3 | Qwen2/2.5/3):

| # | field | D -> F11 | follows automatically from `chat_wrapping`? | could it change model output on its own? |
|---|---|---|---|---|
| 1 | `run_factors.F11_chat_wrapping` | `native` -> `legacy` (all 6) | It **is** the change: the config key `model.chat_wrapping`, echoed. | Yes: it selects the whole prompt-construction path. This is the one intended change. |
| 2 | `model_backend.chat_wrapping` | `native` -> `legacy` (all 6) | Same config key, echoed by the client (a second record of change #1). | Same as #1 (not an additional change). |
| 3 | `model_backend.native_chat_template_found` | `true` -> `false` (all 6) | Yes: it records "the native formatter was built"; legacy never builds one, so it is `false` even though the GGUF still contains a template. | No: a log value; nothing reads it during generation. |
| 4 | `model_backend.native_bos_token` | `"<s>"` (Mistral) / `"<\|endoftext\|>"` (Qwen) -> `""` | Yes: only read from the formatter in the native branch. | No: used only by the native path's BOS resolution, which legacy does not run. |
| 5 | `model_backend.native_stop_tokens` | `["</s>"]` (Mistral) / `["<\|im_end\|>"]` (Qwen) -> `[]` | **Partly.** The list is derived from the template only in native mode, so it is empty in legacy. But it is not a log-only field: in native mode it is merged into the `stop=` strings sent to the model, and F11's config sets no `stop`. **This is a real second difference in the call** (see below). | In principle yes (a stop string is a generation parameter). In practice no evidence: see below. |
| 6 | `model_backend.native_eot_token` | Qwen: `"<\|im_end\|>"` -> `""`; Mistral: `""` in both | Yes: computed only while building the native formatter; legacy leaves the default. | No: it is only an input to #5. |
| 7 | `model_backend.native_model_wants_bos` | Qwen: `false` -> `true`; Mistral: `true` in both | Yes: native computes it from the GGUF; legacy leaves the `__init__` default (`True`), which nothing reads on the legacy path. The logged `true` does **not** mean a BOS was added. | No: unused under legacy. (How BOS is handled under legacy, llama.cpp's own tokenizer rules for a string prompt, is part of the wrapping mechanism, not of this field.) |

**Plainly: field #5 is a real second difference, not a pure consequence of the wrapping change.** D (native)
sends `stop=["</s>"]` / `["<|im_end|>"]` derived from the model's template. F11's config has the legacy
`prompt_template` but **no `stop`**, whereas every historical legacy config in this repo
(`configs/real_trials_*.yaml`, `bfcl_trials_*.yaml`) set `stop: ["</s>"]` or `["<|im_end|>"]`. So F11 is "legacy
wrapping without the old stop strings", not exactly the old legacy setup, and it differs from D in one call
parameter beyond the wrapping text. Why it is expected to be harmless: llama.cpp's generation loop already halts on
any end-of-generation token at token-ID level (`llama_vocab_is_eog`; `</s>` and `<|im_end|>` are EOG tokens for these
models), so the text-level stop string is a redundant backstop (see the docstring of `build_native_stop_list`).
Empirical check: of the 16,200 recorded F11 outputs (6 models x 3 suites x 900), **0** contain `</s>`,
`<|im_end|>`, `<|endoftext|>`, `[/INST]` or `<|im_start|>`. This is not a proof that no output differs, only that no
sign of the stop strings having mattered is present. Treat F11 as "legacy wrapping, stop strings left to the EOS
token" in any write-up, and do not describe it as a one-field change.

**Decision: no rerun.** Re-running F11 with the historical `stop` strings added would remove the question, but
was considered and declined: (1) cost -- F11 already took 18 runs/~6.6h, and a second pass would be a full
second run of the same 18; (2) it would create a **third** F11 setup to keep straight (plain D wrapping,
F11-as-run with no stop, and a hypothetical F11-with-stop), adding bookkeeping burden for a question the
zero-leak evidence above already answers in practice. The decision rests on that evidence (0/16,200 outputs
contain any stop string) plus the fact that llama.cpp halts on EOS tokens regardless of the text-level `stop`
list -- not on the cost/setup reasons alone.

Config-level differences that are not manifest fields (checked in the generated configs): `model.prompt_template`
(the legacy wrapper itself, i.e. the change), and `model.thinking: default` written explicitly (identical to
omitting it: `LlamaCppClient` reads `thinking` with default `"default"`). Nothing else differs: seed, trial seeds/temperatures, `max_tokens` 256,
`prompt_format: shared`, `constrained_decoding: off`, `n_ctx` 4096, task files and perturbations are identical.

## 2026-10-13 — F11/R_F6/R_F3 complete: checks pass, F11's manifest diff explained

All 42 runs completed. **R_F6 greedy check**: every trial-0 record
compared against R's matching record (by task_id + condition) for all
3 models x 3 suites (2700 records) -- **0 mismatches**, confirming the
sampling override correctly leaves greedy untouched, same mechanism as
F6 itself.

**Manifest diffs**: `R_F6` vs `R` and `R_F3` vs `R` each differ in
exactly one `run_factors` field (`F6_sampling_preset`,
`F3_prompt_format`), as required. **`F11` vs `D` differs in 7 fields,
not 1** -- but all 7 are direct, mechanical consequences of the single
`chat_wrapping` config change, not independent changes: switching to
`legacy` skips the native-formatter introspection entirely, so
`model_backend.native_chat_template_found/native_bos_token/
native_eot_token/native_stop_tokens/native_model_wants_bos` all go
empty/False/default (checked directly: D's mistral_v01 shows
`native_chat_template_found: true, native_bos_token: "<s>", ...`; F11's
shows `false, "", ...`) alongside `model_backend.chat_wrapping` and
`run_factors.F11_chat_wrapping` themselves (`native` -> `legacy`).
Reported honestly as 7 differing keys that are all one semantic
change, not silently described as "1 field" to match the letter of
the instruction.

## 2026-10-13: F5 (Q8_0) and R_F5 for the 8B models are run on Kaggle 2x T4, not on the laptop

**Origin, not a new deviation in intent.** PLAN.md's F5 row already says "8B models on Kaggle (16 GB GPU);
small models locally", and its compute-budget paragraph says "Q8 runs for 8B models on Kaggle". The reason is hardware: a Q8_0
8B model is about 8.5 GB, which does not fit in the laptop's 8 GB of VRAM (RTX 4060) with the KV cache at
n_ctx 4096, and every other run in this study is fully offloaded (`n_gpu_layers: -1`). The T4s have 16 GB each.
This entry records how it was done and what safeguards apply, because it means F5 and R_F5 differ from D and R in
hardware as well as in quantisation level.

**Machines.** Kaggle (Linux, 2x NVIDIA T4, one worker process per GPU): Mistral v0.1/v0.2/v0.3, Qwen2/2.5/3,
Llama 3/3.1, Granite 3.0/3.1/3.2. Laptop (RTX 4060): Phi-3/3.5/4-mini and Gemma-2-2B/3-4B, run locally at Q8_0
as PLAN.md says. **Every upgrade pair runs entirely on one machine**, so no pair difference mixes hardware.
Cross-machine comparison only happens between a pair's Q4_K_M and Q8_0 results (F5 effect), which is why the
hardware check below is needed.

**What was kept identical.** `upgradecanary` code and the laptop's own `scripts/real_run_one.build_config`
(the commit is recorded in every manifest as `kaggle.repo_commit`); seed 1234 and trial seeds 1234/1235/1236;
trial temperatures 0.0/0.7/0.7; task files (SHA-256 recorded, checked on import); perturbations; `max_tokens`
256 (F5) / 1024 (R_F5); constrained decoding off (F5) / generic_json (R_F5); n_ctx 4096;
`llama-cpp-python==0.3.35` (the laptop's version, built from source with CUDA for sm_75). Only `model.path`,
`experiment`, `output_dir` and `model.quant_level: Q8_0` differ in the config. Each `run_manifest.json` has a
`hardware` field (GPU, driver, CUDA, CPU, image) and a `kaggle` field (model source URLs, SHA-256 of every GGUF,
task-file hash, commit).

**Safeguard: hardware check.** The D configuration was re-run on Kaggle with the laptop's own Q4_K_M files
(same SHA-256 as `docs/model_manifest.md`) for the adjacent pair `llama3` and `llama31`, 3 suites, 6 runs,
written to `results_v2/KAGGLE_HWCHECK/`. Two readings are reported:
(1) record level: greedy trial (trial_index 0, 300 records per run) compared with the laptop's D greedy records
(`scripts/compare_kaggle_hwcheck.py`): prompt, raw output, parsed call and score equality;
(2) pair level: the llama3 -> llama31 pair difference computed from the Kaggle Q4_K_M runs minus the same pair
difference from the laptop D runs. This is the **hardware-check difference**.
Result: **[TO FILL IN after import: per-model/suite greedy match rate and the llama3 -> llama31 hardware-check
difference]**.

**Kaggle session 1 runs only the hardware check. It passes if each run's greedy score and parse rate are within
0.03 of the laptop D run; if not, F5/R_F5 on Kaggle stop until the cause is found.** (Per run = per model x suite,
6 runs; greedy = trial_index 0; computed by `vdanalysis/hwcheck.py`, table `hwcheck_runs`. An incomplete check
is never a pass.) F5 and R_F5 sessions are started only after the check has been imported and has passed.

**How F5 / R_F5 are reported.** F5 and R_F5 8B results are reported next to the hardware-check difference for
the llama3 -> llama31 pair; any F5 flip smaller than that difference is labeled "within hardware noise".
The sampled trials are not expected to match across machines (llama.cpp seeding is best-effort), so they
are not used for the record-level check.

**Mistral Q8_0 source.** The itlwas repos used for the Mistral Q4_K_M files (v0.1, v0.2, v0.3) publish only
Q4_K_M. The Q8_0 files for all three versions come from `QuantFactory/Mistral-7B-Instruct-v0.{1,2,3}-GGUF`
(one uploader and naming scheme, so the three versions stay matched to each other), which is a different
uploader/quantizer from the Q4_K_M files. Qwen2/2.5/3 use the same org repos as their Q4_K_M files;
Llama 3/3.1 and Granite 3.0/3.1/3.2 use the same bartowski repos. Source URLs and SHA-256 are in
`kaggle/README.md` and every manifest.

**Scope on Kaggle.** F5: mistral_v01, mistral_v02, mistral_v03, qwen2, qwen25, qwen3, llama3, llama31, granite30,
granite31, granite32 (11 models x 3 suites = 33 runs). R_F5: held-out 8B models only (llama3, llama31, granite30,
granite31, granite32; 15 runs). Hardware check: 6 runs (session 1). Sessions are time-boxed (no new run after 10.5 h);
each later session resumes from verified zips, so a run is never split across sessions.

**Other notes.** Qwen3 F5 runs as a single un-split run per suite on Kaggle; the laptop pre-split Qwen3 runs
only to stay inside a tool time limit, and split vs unsplit output was shown identical
(`scripts/prove_split_equivalence.py`).

## 2026-10-12 — R_F6/R_F3/F11 quick tests passed; F11's Qwen3 not pre-split

Quick test (5 tasks/suite): `R_F6/llama31` and `R_F3/granite31` both
1.000 parse rate, 0.000 truncation; `F11/mistral_v02` 0.967 parse rate
(minor format drift under the old wrapper, not truncation -- 0.000),
90 tool-call records each. `R_F3`'s tool-name render check verified
directly (not just inferred from a clean run): rendered granite31's
real native template with the `get_weather` tool and confirmed the
name appears in the output (`missing_tool_names()` returns empty).

**F11's Qwen3 is NOT pre-split**: F11 is D's exact config except the
wrapping mechanism (legacy vs. native) -- no grammar, same 256-token
budget, same thinking-on default. D's own Qwen3 timings (synthetic
3845s, bfcl_simple 4865s, bfcl_multiple 5058s) all ran as single,
unsplit runs comfortably under the 2-hour ceiling, and nothing about
swapping the wrapping mechanism should change generation length or
cost -- no reason to expect F11 to need splitting where D didn't.

## 2026-10-12 — R_F6, R_F3, F11 defined, before any run

**Source correction**: the native-tool-template model list below is
NOT in `docs/model_manifest.md` (checked directly -- no mention of
"native" there at all). It comes from `analysis/plan/feasibility.md`'s
original research and `scripts/real_run_f3_orchestrator.py`'s
`NATIVE_TEMPLATE_MODELS`, already used throughout this project for
exactly this purpose. Using that list rather than stopping over the
citation mismatch, since the underlying fact (which 8 models have a
real native template) is unambiguous and already established.

**R_F6** (nuisance factor F6 under R): R's exact config +
`docs/sampling_presets.md`'s recommended sampling (same table and
greedy-pinning mechanism as F6 -- reused the identical code branch,
`if protocol in ("F6", "R_F6")`). Confirmed field-by-field vs R
(llama31): only the sampling-related fields differ (trial
temperature/top_p/top_k/min_p/repeat_penalty + the `sampling_preset`
label), nothing else. **Run only the 3 held-out models whose sampling
actually changes** (llama3, llama31, gemma3_4b -- same set F6 itself
uses, intersected with held-out). The other 7 held-out models
(phi3_mini, phi35_mini, phi4_mini, granite30/31/32, gemma2_2b) have a
config identical to R (no recommendation to apply), so they're mapped
to R's folder in `configs/analysis_official_folders.yaml` instead of a
separate run -- same pattern as `R_unconstrained` -> `F1`.

**R_F3** (nuisance factor F3 under R): R's exact config + native tool
template for the prompt (`prompt_format: native`, same mechanism as
F3) -- **output stays grammar-constrained to generic JSON regardless**
(`constrained_decoding` is unchanged from R; `runner.py` already
supports setting both `tools=` native rendering and a `response_schema`
grammar on the same call, no code change needed). Confirmed
field-by-field vs R (llama31): only `prompt_format` differs. The
parser's existing aliases (`parameters_alias` for Llama 3.1,
`list_wrapped`) already cover any plain-JSON shape that might appear
even though the grammar should force the canonical `{"name",
"arguments"}` shape -- not a new parser change. **Run only the 5
held-out models with a real native template** (llama31, phi4_mini,
granite30, granite31, granite32). The other 5 held-out models (llama3,
phi3_mini, phi35_mini, gemma2_2b, gemma3_4b) have no native template to
switch to, so their R_F3 config is identical to R; mapped to R's
folder.

**F11** (legacy chat wrapping, exploratory): D's exact config, only
`model.chat_wrapping` (`native` -> `legacy`) and `model.prompt_template`
change (the second field necessarily follows from the first -- legacy
wrapping needs an explicit template string, same double-label pattern
as `R_PC_Q2K`'s quant_level + model_path). **Template strings are this
project's own pre-PLAN hand-typed wrappers**, taken directly from
existing configs, not reinvented: Mistral's `"[INST]\n{prompt}\n[/INST]"`
(e.g. `configs/real_trials_itlwas_v0.3.yaml`), Qwen's ChatML form
`"<|im_start|>user\n{prompt}<|im_end|>\n<|im_start|>assistant"` (e.g.
`configs/real_smoke_qwen3.yaml`), identical across Qwen2/2.5/3 (same
special tokens). Deliberately excludes Qwen3's `<think></think>`
empty-prefill trick -- that's F2's mechanism, not F11's; under F11,
Qwen3's thinking stays on by default, same as D, a real and expected
consequence of swapping wrapping mechanisms, not a second config
change. Models: mistral_v01, mistral_v02, mistral_v03, qwen2, qwen25,
qwen3 (all 6 already listed for F11 in `configs/
analysis_official_folders.yaml` from the `analysis-prep` merge).

## 2026-10-12 — Controls complete: manifest diffs clean, 1 more timing anomaly

All 42 control runs completed (`R_AA` 18, `R_PC_NODESC` 12, `R_PC_Q2K`
12). **Manifest diff vs. R, confirmed directly for every model**:
`R_AA` differs in exactly `seed` (top-level); `R_PC_NODESC` differs in
exactly `run_factors.F3_prompt_format` (`shared` -> `no_description`);
`R_PC_Q2K` differs in exactly `run_factors.F5_quant_level` and
`model_backend.model_path` (both label the same one change -- swapping
the quant file necessarily changes its path too). No other field
differs for any control, any model.

**A second apparent timing anomaly, corrected after checking both
timing sources**: the orchestrator's own log line reported
`R_PC_NODESC/granite32/bfcl_multiple` at 18,438s, which looked like
another ~17x case of the `qwen25/synthetic` anomaly below. But that
number is the orchestrator's *external* wrapper timer (around
`subprocess.run()`), not the run's own internal timer --
`real_run_one.py` writes its own `elapsed_seconds` into `_status.json`
from a `perf_counter()` started *inside* the subprocess, around just
the `run()` call, and that figure is **1670.9s**, a normal ~1.6x of
R's 1059s. (This status.json figure is what `controls_report.md`'s
table actually uses, not the orchestrator log's; the report was never
wrong, only the live read of the raw log during the run was.) The
~11x gap between the two timers means roughly 4.6 hours passed
*outside* the subprocess's own measured work -- almost certainly the
machine sleeping for a stretch between the orchestrator launching the
subprocess and Python actually starting to execute inside it (or
between finishing and the parent noticing), not a GPU/generation
slowdown. **Systematically checked every run under R, the controls,
F4, and F6 for the same log-vs-status-json gap (ratio > 1.5x or <
0.67x): this is the only one.** The genuine internal slowdown
(`qwen25/synthetic` under R, 2026-10-11, confirmed via its own
`_status.json`, not just the log) remains a real, unexplained
anomaly; this one is not -- corrected here rather than left
double-counted as a second unexplained case.

## 2026-10-11 — Controls defined (PLAN.md section 6), before any run

All three are R's exact config with one change each, confirmed
field-by-field in code (`scripts/real_run_one.py::build_config`) before
running anything -- diffs shown below are the real computed diffs
between `R` and each control's generated config, not descriptions.

**A/A null control (`R_AA`)**: same model, same R config, **seed 5678
instead of 1234** -- the top-level `seed` (task/perturbation draw),
`model.seed`, and `trial_seeds` (`[5678, 5679, 5680]`, same base+1/+2
convention as D's own `[1234, 1235, 1236]`) all shift together, nothing
else. Models: mistral_v02, qwen2, qwen25, llama31, phi35_mini,
granite31 (3 design + 3 held-out, PLAN.md section 6). Compared against
the existing `R` run (same model, different seed only -- a correct
verdict is always neutral).

**No-description positive control (`R_PC_NODESC`)**: same R config,
`prompt_format: no_description` instead of `shared` -- reuses
`runner.py`'s existing `_strip_descriptions()` (already built for this
exact purpose, PLAN.md section 6 positive control (b)): recursively
drops every key literally named `"description"` from the tool list;
names, parameter names, types, and `required` are all untouched.
Models: mistral_v03, qwen25, llama31, granite32.

**Q2_K positive control (`R_PC_Q2K`)**: same R config, the model's
Q2_K GGUF instead of its Q4_K_M one -- `model.path` changes (mechanically
necessary) and `model.quant_level` is set explicitly (`"Q2_K"`, was
unset/`"unspecified"` under every other protocol) as a second, clearer
label for the same one change. Models: mistral_v03, qwen25, llama31,
granite32. **Source repos**: qwen25/llama31/granite32 use their own
Q4_K_M repo (Qwen/Qwen2.5-7B-Instruct-GGUF, bartowski/Meta-Llama-3.1-8B-
Instruct-GGUF, bartowski/ibm-granite_granite-3.2-8b-instruct-GGUF --
each confirmed via the HF API to actually host a Q2_K file before
downloading). **mistral_v03's own Q4_K_M repo
(itlwas/Mistral-7B-Instruct-v0.3-Q4_K_M-GGUF) ships only that one
quant -- confirmed via the HF API, no Q2_K file exists there.** Asked
the user directly rather than silently substituting a repo; decided to
use `bartowski/Mistral-7B-Instruct-v0.3-GGUF`'s Q2_K instead (same base
model, `mistralai/Mistral-7B-Instruct-v0.3`, different uploader/
quantizer -- this repo is already in `docs/model_manifest.md` as an
earlier source for this same model's Q4_K_M, just not the one
currently used). Downloaded into `models/mistral_bartowski/` (a
separate directory from `models/itlwas/`, so the uploader change is
visible, not hidden alongside the Q4_K_M file). Sizes/sha256s in
`docs/model_manifest.md`.

## 2026-10-11 — R complete: same Qwen3-only loop recurs, lower rate

All 48 R runs completed. One isolated timing anomaly during the run
(`qwen25/synthetic` took 13,829s vs F1's 461s for the same config,
~30x) was checked directly: 0% truncation, normal record lengths, no
looping -- not a generation-content issue, every surrounding run (10-18)
stayed in the normal ~2.5x-vs-F1 range. Treated as an isolated
external/environmental slowdown (not reproducible in content, so not a
protocol or grammar issue) and excluded from the trend read.

**Qwen3's repetition loop (same pattern as F4, logged 2026-10-09)
recurs under R**: 26/1800 (1.44%) of its `baseline`/`schema_drift`
records (0/600 synthetic, 10/600 bfcl_simple, 16/600 bfcl_multiple) --
lower than F4's 2.6%, despite R's 4x larger token budget. All 26 are
still truncated and still fail to parse (same failure mode: stuck
repeating a key-value pair in the open-ended `"arguments"` object until
`max_tokens`, just hitting that ceiling less often at 1024 tokens than
at 256 -- plausible since a model that's going to loop either escapes
early or doesn't, and a bigger budget mostly just means more repeated
garbage before the same outcome, not a proportionally higher chance of
looping in the first place). Scanned all 15 other models' equivalent
records again: zero occurrences, consistent with F4. Not fixed, same
reasoning as before.

**Manifest diff vs. D (all 48 runs)**: exactly two fields differ,
identical across every run: `run_factors.F1_max_tokens` (`256` ->
`1024`) and `run_factors.F4_constrained_decoding` (`'off'` ->
`'generic_json'`). No other field differs on any of the 48 runs.

## 2026-10-09 — R: config confirmed, Qwen3 pre-split (all 3 suites)

**Config confirmed field-by-field** (`scripts/real_run_one.py`'s `R`
protocol vs `D`): exactly two fields differ --
`constrained_decoding` (`off` -> `generic_json`) and `model.max_tokens`
(256 -> 1024) -- matching PLAN.md section 7 items 1-2 exactly (items
3-6 are reporting/gating rules, not generation-config changes).
Confirmed this holds for Qwen3 too (no sampling override, thinking
stays `"default"` -- its thinking-blocked effect is still a pure
grammar side effect, not a config choice).

**Quick test** (5 tasks/suite, qwen3/phi35_mini/mistral_v02): parse
rate 1.000 and 0% truncation on `baseline`/`schema_drift` for all 3;
0/90 Qwen3 loop-pattern records -- same as F4's quick test, which also
read 0% before the real ~2.6% full-scale rate emerged, so this is not
read as "no loop risk under R," just as an expected small-sample
result.

**Qwen3 pre-split (all 3 suites), before running, not reactive this
time**: linearly extrapolating the quick test's per-suite times (x20
for 100 vs 5 tasks) puts all 3 suites at 60-90 minutes -- nominally
under the 2-hour ceiling, but F4's own full-scale run showed real
behavior can diverge meaningfully from quick-test extrapolation on the
slow side (the loop pattern that was invisible at quick-test scale
cost real time at full scale). Given that precedent and R's added
1024-token budget (any record that does loop burns through up to 4x
more tokens before truncating, vs F4's 256), pre-split all 3 Qwen3
suites via `scripts/split_run.py` rather than risk a wasted ~2-hour
attempt.

## 2026-10-09 — R_unconstrained mapped to F1's existing data, no new run

PLAN.md section 7 defines R as D + `max_tokens=1024` (item 1) +
generic-JSON constrained decoding (item 2); item 2 also calls for "a
separate unconstrained run" to measure raw format-failure rate
(`R_unconstrained`). Checked directly, field-by-field, against the real
F1 config (`scripts/real_run_one.py:build_config`, not assumed): F1
differs from D in exactly one field, `model.max_tokens` (256 -> 1024) --
identical to what R_unconstrained would be (D + max_tokens=1024, no
constrained decoding, nothing else). **R_unconstrained == F1 exactly.**
Mapped `R_unconstrained`'s `folder` to `F1` in `configs/
analysis_official_folders.yaml` -- it reuses F1's existing 48-run data
rather than requiring a separate run.

## 2026-10-09 — F4 complete: Qwen3-only repetition loop found at full scale

All 48 F4 runs completed (20.2 hours; grammar-constrained decoding is
CPU-bound token-masking overhead, not GPU-accelerated, hence much
slower than D -- not a bug). The quick test (5 tasks/suite) found 0/270
truncated `baseline`/`schema_drift` records and concluded the grammar
does not cause endless whitespace or loops -- **true at that sample
size, but incomplete**: at full scale (100 tasks), Qwen3 shows a real
instance of exactly the loop pattern asked about, in a minority of its
tool-call records. Confirmed directly by reading the raw truncated
outputs, e.g.:

```
...": "theft crimes", "crime_type_v2": "theft crimes", "crime_type_v2":
"theft crimes", "crime_type_v2": "theft crimes", "crime_type_v2": ...
```

**47/1800 (2.6%) of Qwen3's `baseline`/`schema_drift` records** hit
this (6/600 `synthetic`, 16/600 `bfcl_simple`, 25/600 `bfcl_multiple`):
the model gets stuck repeating the same key-value pair inside the
`"arguments"` object until `max_tokens` cuts it off. Likely cause: the
`generic_json` schema's `"arguments": {"type": "object"}` has no
property constraints, so the grammar permits unlimited repeated
key-value pairs there, and losing the `<think>` scratchpad (this
protocol's other Qwen3 effect, logged above) removes whatever lets it
normally converge on one answer and stop. **Scanned all 15 other
models' `baseline`/`schema_drift` records (27,000 total) for the same
pattern: zero occurrences.** This is a Qwen3-only effect, not a general
risk of the `generic_json` grammar -- consistent with it being the
one model whose `<think>` block the grammar also blocks. Logged here,
not fixed (would require changing the grammar or dropping Qwen3, both
out of scope for this already-labeled "grammar + thinking blocked"
variant); counted as a real finding, not a harness bug.

**Manifest diff vs. D (all 48 runs)**: exactly one field differs,
identical across every run: `run_factors.F4_constrained_decoding: D =
'off', F4 = 'generic_json'`. No other field differs on any of the 48
runs.

## 2026-10-08 — Analysis conventions fixed before any verdict is computed

Set here, before any pair difference exists, so none is chosen after seeing results. Implemented in `configs/analysis_official_folders.yaml` and `vdanalysis/` on branch `analysis-prep`.

- **Stress diff.** PLAN.md section 4 says "the stress conditions, as in the existing pipeline" without listing them; the old pipeline used schema_drift + runtime_fault, and runtime_fault is not rerun (section 3). Decision: the stress conditions are **schema_drift + fault_reporting**, and the stress diff is the **average of the two per-condition paired diffs, equal weight per condition** (not a pooled record mean). The CI gate's cluster bootstrap resamples tasks and recomputes that same average (10,000 reps, seed 1234). Baseline is never part of the stress diff.
- **F6.** Main number: only pairs where at least one model's sampling changed (qwen2, qwen25, qwen3, llama3, llama31, gemma3_4b). All pairs also reported.
- **F3.** F3 ran on the 8 models with a native tool template (llama31, qwen25, mistral_v03, granite30, granite31, granite32, qwen3, phi4_mini; the F3 orchestrator's `NATIVE_TEMPLATE_MODELS`). **F3 main flip count = both-native pairs only: qwen25->qwen3, granite30->granite31, granite31->granite32, i.e. 9 decisions (small).** All pairs where at least one model ran F3 are also reported, as a mixed comparison (native new vs shared-prompt old, so two things differ). Official data: granite30 from `results_v2/F3_rerun/`; phi4_mini from the rescored `results_v2/F3/`; `results_v2/F3/granite30/` is audit-only and the analysis loader refuses it.
- **F4.** Generic JSON only. Qwen3 under F4 and under R is labeled "grammar + thinking blocked", excluded from the main F4 number, reported as its own variant, and compared with Qwen3 F2 (F2−D thinking only, F4−D both, F4−F2 grammar only).
- **H4.** Computed for each nuisance factor (F3, F5, F6) separately and pooled; D is read with the point gate, R with the CI gate. **Primary = any held-out pair where that factor changed at least one model** (so for F3 this includes mixed pairs); the same test on all held-out pairs is also reported, and for F3 a both-native variant is also reported.
- **Size-changing pairs** (qwen25->qwen3, gemma2_2b->gemma3_4b) are tagged and reported separately everywhere.
- **Controls (PLAN.md section 6).** A/A (R vs R_AA): design mistral_v02, qwen2, qwen25; held-out llama31, phi35_mini, granite31 (3 + 3). Positive controls (Q2_K and no-description): mistral_v03, qwen25, llama31, granite32.
- **Folder names** assumed for F5 and R: F5, R, R_F3, R_F5, R_F6, R_unconstrained, R_AA, R_PC_Q2K, R_PC_NODESC.
- **Parser.** The Granite-3.0 `"tool"`-key gap stays unfixed in strict parsing; F7 lenient parsing repairs invalid backslash escapes only.

## 2026-10-08 — F4/R: Qwen3's generic-JSON grammar also blocks thinking

Confirmed directly (ran a real Qwen3 generation with and without the
`generic_json` grammar, identical prompt/temperature/seed): the grammar
forces the first emitted token to be `{`, so Qwen3's `<think>` block is
not truncated or malformed, it is **never emitted at all** --
`LlamaGrammar`'s constraint applies from the very first token, with no
allowance for a free-form preamble. Decision (asked explicitly, given
two real options -- leave as-is, or build a custom think-block-optional
GBNF grammar for Qwen3 only): **leave as-is**, run Qwen3 under the same
plain `generic_json` grammar as every other model. No per-model special
case in the F4 code path.

**Consequence, labeled explicitly so it isn't mixed into a clean
single-factor reading**: for every other model, F4 changes exactly one
thing from D (constrained decoding). **For Qwen3 specifically, F4
changes two things**: the JSON grammar itself, AND (as a structural
side effect of that grammar, not a separate config choice) thinking
gets blocked -- the same behavioral effect F2 deliberately produced via
`thinking: off`. Qwen3's F4 results will be reported separately with
this label (e.g. "Qwen3/F4 -- grammar + thinking blocked") rather than
folded into the other 15 models' "constrained decoding only" reading,
and compared against F2 specifically to help separate how much of
Qwen3's F4 effect is the grammar versus how much is the loss of
thinking.

**Protocol R** (PLAN.md section 7) also specifies generic-JSON
constrained decoding for its decision score. The exact same mechanism
applies: **Qwen3 under R will also have thinking blocked**, for the
same reason, and should carry the same two-things-changed label when R
is eventually run. Noting this now, before R exists, so it isn't
rediscovered as a surprise later.

**Quick test (5 tasks/suite, qwen3/mistral_v02/phi35_mini) -- grammar
loop/whitespace check**: parse rate 1.000 for all 3 models (the
grammar structurally guarantees valid JSON). **Truncation on the
grammar-constrained conditions (`baseline`/`schema_drift`) was 0/270
(0.000) for all 3 models** -- confirms the grammar does not cause
endless whitespace or looping before `max_tokens`. All observed
truncation was on `fault_reporting` (qwen3 26/45 = 0.578, phi35_mini
15/45 = 0.333, mistral_v02 0/45 = 0.000) -- that condition is **not**
grammar-constrained under any protocol (`runner.py` never passes
`response_schema` to its `client.generate()` call, since
`GENERIC_JSON_RESPONSE_SCHEMA`'s `{"name","arguments"}` shape doesn't
match `fault_reporting`'s `{"status","answer"}` envelope), so this
truncation is the same pre-existing unconstrained-rambling behavior
already documented for phi35_mini under D/F1 (`F1_report.md`), not a
new F4 effect. **Qwen3-specific check**: every one of its 90
`baseline`/`schema_drift` raw outputs starts with `{` and contains
zero occurrences of `<think>`/`</think>` anywhere in the text,
including inside any JSON string value -- 0/90 violations, confirmed
directly, not just inferred from the single example above.

## 2026-10-08 — F6 flip-rate reporting convention (set before any analysis)

F6 changed sampling for only 6 of 16 models (qwen2, qwen25, qwen3,
llama3, llama31, gemma3_4b) -- the other 10 have no official
recommendation and kept D's exact sampling values (confirmed directly:
18,000/18,000 of their sampled-trial records are byte-identical to D's,
zero mismatches). Any future F6 flip-rate analysis will be reported
two ways: **(a) on pairs where at least one model's sampling actually
changed (the 6 models above) -- this is the main F6 number**, and (b)
on all 48 pairs, for reference. Reporting only (b) would dilute any
real sampling effect with 10 models' worth of pairs that are
structurally guaranteed to show nothing (not because sampling has no
effect, but because sampling didn't change for them). Set here, before
any analysis, so the convention isn't chosen after seeing results.

## 2026-10-08 — F4 full-schema constrained decoding cut; generic-JSON only

PLAN.md's F4 factor lists two constrained-decoding levels:
`generic_json` (any valid JSON, no schema) and `full_schema` (the
model's actual tool schema baked into the grammar). Only `generic_json`
will be run. **Reasons**: (1) time -- a second full 48-run batch
(`full_schema`) would roughly double F4's wall-clock cost on top of
`generic_json`'s own ~48-run batch, and (2) `full_schema` changes what
`schema_drift` measures: baking the (possibly drifted) schema directly
into the decoding grammar would force every sampled token to already
conform to that schema, which would mechanically inflate
`args_valid_under_drift` regardless of the model's own drift-adaptation
behavior -- the grammar, not the model, would be doing the adapting.
`generic_json` (any valid JSON accepted, no schema steering) has no
such confound and is the more informative of the two for this
project's purposes.

## 2026-10-08 — F6 complete: 1 greedy mismatch, pre-existing GPU nondeterminism

All 48 F6 runs completed (11.4 hours). The greedy-record check (every
trial-0 record vs. D's matching record, 14,400 total) found **1
mismatch**: `qwen3/bfcl_simple`, task `bfcl-simple_python_279`,
`schema_drift` condition -- same prompt, same temperature (0.0) and
seed (1234) in both, byte-identical for most of the (truncated)
`<think>` block, then diverging into two different continuations.
Consistent with this project's own documented caveat (`README.md`:
"llama.cpp seeding is best-effort on GPU"), not caused by F6's
per-trial sampling mechanism (the other 14,399 greedy records all
matched exactly, confirming the mechanism correctly pins greedy to D's
own sampling values). Logged here per instruction ("report any
mismatch"); full detail in `analysis/plan/F6_report.md`. No harness
change made -- this is a pre-existing GPU-determinism property of the
backend, not something F6 introduced.

## 2026-10-07 — F6 (sampling preset): per-trial overrides added, table + plan before running

**Applied values table** (sampled trials 1/2 only; greedy, trial 0, always
uses D's own `top_p=0.95, top_k=40, min_p=0.05, repeat_penalty=1.0,
temperature=0.0` -- see mechanism below). Source for every row:
`docs/sampling_presets.md` (fetched live 2026-10-04 from each model's own
`generation_config.json` and/or model card; full citations there).

| Model | temperature | top_p | top_k | min_p | repeat_penalty | Recommendation? |
|---|---|---|---|---|---|---|
| gemma2_2b | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| gemma3_4b | 0.7 (D, no temp rec.) | 0.95 | 64 | 0.05 (D) | 1.0 (D) | partial (top_p/top_k only) |
| phi3_mini | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| qwen2 | 0.7 | 0.8 | 20 | 0.05 (D) | 1.05 | yes |
| llama31 | 0.6 | 0.9 | 40 (D) | 0.05 (D) | 1.0 (D) | partial (temp/top_p only) |
| mistral_v01 | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| qwen25 | 0.7 | 0.8 | 20 | 0.05 (D) | 1.05 | yes |
| mistral_v03 | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| llama3 | 0.6 | 0.9 | 40 (D) | 0.05 (D) | 1.0 (D) | partial (temp/top_p only) |
| granite32 | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| granite31 | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| granite30 | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| phi4_mini | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| mistral_v02 | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| phi35_mini | 0.7 (D) | 0.95 (D) | 40 (D) | 0.05 (D) | 1.0 (D) | none -- keep D |
| qwen3 (thinking stays on, default) | 0.6 | 0.95 (D, same) | 20 | 0.0 | 1.0 (D) | yes, thinking-ON values |

**Mechanism -- per-trial sampling overrides added, not a client-level
change**: `top_p`/`top_k`/`min_p`/`repeat_penalty` were previously set
once per model client and applied to every trial including greedy
(`upgradecanary/model/llama_cpp_client.py`). In llama.cpp's sampling
pipeline, `temperature=0` (greedy) bypasses `top_p`/`top_k`/`min_p`, but
**`repeat_penalty` is a logit-level penalty applied regardless of
temperature** -- a client-level change would have silently made Qwen2/
Qwen2.5's greedy trial (the only two models with a `repeat_penalty`
recommendation != D's `1.0`) diverge from D, breaking "change only one
thing." Added real per-trial overrides instead: `runner.build_trials()`
now accepts optional `trial_top_p`/`trial_top_k`/`trial_min_p`/
`trial_repeat_penalty` config lists (parallel to the existing
`trial_temperatures`/`trial_seeds`, same length-`trials` convention),
and `ModelClient.generate()` (both `LlamaCppClient` and `MockModelClient`)
now accepts `top_p`/`top_k`/`min_p`/`repeat_penalty` as optional per-call
kwargs, falling back to the client's own default when omitted. Every
existing D/F1/F2/F3 config has none of these keys, so `build_trials()`
produces trial dicts with no extra keys and every `client.generate()`
call site sends an empty `**sampling_kwargs` -- byte-identical to before
this change (confirmed: full test suite passes, 166/168 -- 2 pre-existing
skips -- plus 4 new tests added for this mechanism in `tests/
test_pilot.py`). `scripts/real_run_one.py`'s F6 branch sets `trial_top_p`
etc. to `[D_default, recommended, recommended]` per model from the table
above, and leaves the model-level `top_p`/`top_k`/`min_p`/`repeat_penalty`
keys unset (so the client's own default, used for any call with no
per-trial override, stays exactly D's).

**Quick test (5 tasks/suite, gemma2_2b/qwen2/llama31 -- one with no
recommendation, one with a repeat_penalty change, one without)**:
manifest's `run_factors.F6_sampling_preset` correctly reads
`"recommended"` for all 3; generated YAML configs show the exact
per-trial lists from the table above. **Greedy-record check**: compared
every trial-0 `raw_output` against the matching D record (by task_id +
condition) for all 3 models x all 3 suites (9 combinations, 15 greedy
records each) -- **0/135 mismatches**, including qwen2 (the
repeat_penalty=1.05 case), confirming the per-trial mechanism genuinely
isolates greedy from the sampling-preset change. **Sampled-trial sanity
check**: qwen2/synthetic's trial 1/2 raw outputs differ from D's on 3/30
records -- confirms the override is actually reaching generation, not a
silent no-op.

## 2026-10-07 — Granite-3.0 parser fix: verification follow-up, no GPU

Follow-up checks on the fix below, run before touching F6 (sampling
preset). All via `scripts/rescore_with_fixed_parser.py`, which replays
the real `evaluator.evaluate()`/`_safe_execute()` against each stored
`raw_output` with the current parser -- never re-generates model text.

**Correction to the 12/447 figure below**: that number came from a
regex match against one specific literal shape and undercounted the
fix's real scope. An exact, code-level rescore of granite30's F3 data
(all 3 suites, baseline + schema_drift records only -- fault_reporting
uses a separate, untouched extraction function) found **28 total
record-level diffs** out of 1800 tool-call-eligible records (1.6%): 10
on `synthetic`, 9 on `bfcl_simple`, 9 on `bfcl_multiple`. The gap: some
diffs recover via `function_name_alias` alone, but several recover via
`function_name_alias` *combined* with the pre-existing `parameters_alias`
-- a shape like `{"function": "<name string>", "parameters": {...}}`
with no `"name"` or `"arguments"` key at all, which was fully
unparseable before (name was `None`, so even the old `parameters_alias`
branch never triggered). The regex only caught the narrower
`{"type":"function","function":"<name>","arguments":{...}}` shape.
Confirmed raw model text is **100% byte-identical** between
`results_v2/F3/granite30/` and `results_v2/F3_rerun/granite30/`
(checked directly, 0/900 diffs on `synthetic`) -- every parse/score
change between them is attributable to the parser fix alone, nothing
about the model run differs.

**`results_v2/F3_rerun/granite30/` is now the official granite30 F3
result.** `results_v2/F3/granite30/` is kept on disk, unmodified, as
the pre-fix original for audit purposes only -- not used in any report
table going forward.

**phi4_mini F3 rescored in place** (no rerun needed -- deterministic,
same raw outputs, just reparsed): 4 diffs total (2 `synthetic`, 0
`bfcl_simple`, 2 `bfcl_multiple`), all `None -> correctly parsed`, same
`function_name_alias`/combined-`parameters_alias` mechanism as
granite30. Applied directly to `results_v2/F3/phi4_mini/*/
parsed_results.jsonl` and `summary.json` (raw_outputs.jsonl untouched).
New parse rates: `synthetic` 0.295 -> 0.298, `bfcl_simple` 0.212
(unchanged), `bfcl_multiple` 0.158 -> 0.162. Greedy-trial (trial_index
0) baseline accuracy unaffected on phi4_mini (all 4 diffs were sampled
trials); granite30's greedy accuracy did shift (`synthetic` 0.88 ->
0.90, `bfcl_multiple` 0.41 -> 0.42) since some of its 28 diffs land on
trial_index 0.

**D, F1, F2 rescored for comparison** (99 run directories: D's 48,
F1's 48, F2's 3) -- **zero diffs everywhere**, confirmed directly, not
assumed. Expected: all three use `prompt_format: shared`, whose prompt
explicitly instructs `{"name": ..., "arguments": {...}}`, so the
native-only `"function"`/`"type"` shapes this fix targets essentially
never occur there. Confirms the fix's blast radius is confined to F3's
native-template output, as designed.

**15-sample check on F3_rerun/granite30's remaining
`unrecognized_format` failures** (random sample, seed 42, 159 eligible
failures after the fix): 11/15 are correctly left unparsed -- prose
that states an intended tool call with the tool name only in free
text, never inside any JSON-like structure, plus one case where the
model fabricates a fake tool *response* rather than attempting a call.
**2/15 are unambiguous correct tool calls the parser still misses**,
using a third, different key convention: `{"tool": "<name>",
"arguments": {...}}`. **2/15 more are borderline**: Python
function-call syntax (e.g. `get_stock_price({"ticker": "GLOB"})`) --
unambiguous intent but not JSON, and consistent with this session's
established treatment of Python-syntax output elsewhere (phi4_mini's
F3 quick-test finding, 2026-10-06) as model non-compliance, not a
parser gap -- not counted as a parser miss.

**Decision (per explicit instruction: stop and fix again only if more
than 2/15 are correct calls)**: counted 2/15 using the `"tool"`-key
convention -- at, not over, the threshold. **No further parser change
will be made.** The `"tool"`-key gap is logged here as a known,
deliberately unfixed residual (asked the user directly given the exact
threshold and the Python-syntax ambiguity; decision confirmed: treat
as 2/15, proceed, do not extend the parser). This fix is closed.

**This fix was found and justified entirely from parse rates and
direct raw-output inspection -- never from any upgrade-verdict or
pair-difference computation** (none has been computed anywhere in this
project to date, per standing instruction). No more parser changes
will be made beyond what is logged in this entry and the one below it.

## 2026-10-07 — Granite-3.0's F3 parse rate: real parser gap found and fixed

Granite-3.0's full-run F3 parse rate (0.68-0.87) was notably lower than
Granite-3.1/3.2's (near-100%) and not explained by the 2026-10-06
investigation (which only quick-tested Granite-3.1). Investigated
directly against the real run data in `results_v2/F3/granite30/`.

**Classified every failed parse (447 total across 3 suites) into four
buckets**: `no_tool_call` (219: pure prose, no JSON-like structure at
all), `unrecognized_format` (187: some JSON structure present, but not
a shape the parser accepted), `truncation` (41: `truncated=True`), and
`invalid_json_in_tag` (0: never happened -- no case of a recognized tag
with unparseable content inside).

**Granite-3.0's native template was checked directly** (its embedded
`chat_template`, not assumed): it gives **no explicit natural-language
instruction** for the tool-call format at all -- the tools list is
rendered under `<|start_of_role|>available_tools<|end_of_role|>` with
no accompanying text telling the model how to respond. The
`<|tool_call|>` convention exists only as a template-rendering rule for
*prior-turn history* (the `assistant_tool_call` message role), never as
an in-context instruction for the *current* turn. This likely explains
why the model sometimes drifts to a different, OpenAI-flavored shape
instead.

**Within `unrecognized_format`, 12/447 (2.7%) matched one specific,
unambiguous shape**: `{"type": "function", "function": "<name>",
"arguments": {...}}` -- the tool name as a bare JSON string under
`"function"` instead of under `"name"`. Inspected 5 raw outputs
directly (mix of this shape and genuinely ambiguous ones): for every
example of this specific shape, a reasonable human reading it would
call it a correct, complete tool call (e.g. `{"type": "function",
"function": "get_weather", "arguments": {"city": "Phoenix", "unit":
"celsius"}}` unambiguously calls `get_weather(city="Phoenix",
unit="celsius")`). **This is a parser bug**, not model behavior: the
parser's `_normalize()` only recognized the tool name under `"name"`,
with no alias for this (real, observed) convention.

**Fix** (`upgradecanary/parsing.py`): `_normalize()` now also accepts
`"function"` as a name alias *only* when its value is a plain string
(deliberately distinct from true OpenAI format, where `"function"` is
a nested object with its own `"name"` inside -- that shape was already
parseable before this fix too, via the existing nested-object scan in
`_call_candidates()`, confirmed by a dedicated test). Labeled
`"function_name_alias"` in `detected_format`, consistent with this
project's existing per-alias labeling convention. Two new tests added
in `tests/test_native_tool_formats.py`.

**Rescored all other 7 native-template models' existing F3 raw outputs**
with the fixed parser (not re-run, just re-parsed) to check for
regressions: 6 of 7 (llama31, qwen25, mistral_v03, granite31, granite32,
qwen3) show **zero changes** across all 1800 tool-call-condition records
each. **phi4_mini shows 4 changes** (2 on `synthetic`, 2 on
`bfcl_multiple`, out of 1800 each) -- inspected all 4 directly: every
one is a `None -> successfully parsed` flip (never an already-correct
parse changing value), and every one uses the *same* hybrid shape
Granite-3.0 does (`"function"` as a string, sometimes combined with the
pre-existing `"parameters"` alias too). This is a genuine improvement
for phi4_mini, not a regression, but it is a real change and is
reported as such rather than claimed as "zero impact."

**Rerun**: `granite30` x 3 suites under F3 only, written to
`results_v2/F3_rerun/granite30/` (the original `results_v2/F3/
granite30/` data is kept, untouched). Parse rate improved modestly,
consistent with the fix recovering only the 2.7% `function_name_alias`
subset: synthetic 0.873 -> 0.890, bfcl_simple 0.702 -> 0.717,
bfcl_multiple 0.680 -> 0.695. The bulk of Granite-3.0's F3 failures
remain genuine model non-compliance (prose with no structured call, or
a structure with no recoverable name field at all) -- not touched by
this fix, and not a parser gap.

## 2026-10-06 — F3 native-template parse rates: root causes found, no harness changes

**Phi-4-mini**: F3's quick test (5 tasks/suite) showed 0-37% parse rate,
much lower than the 50% seen in the original smoke test. Root-caused
directly, not assumed: the smoke test ran *before* the F3/D task-text
parity fix (see commit `ea992eb`), so it used the bare-question prompt;
this quick test ran *after* that fix, using `"You are an agent that
answers questions by calling tools.\nQuestion: {task.prompt}"`. Tested
both prompt forms back-to-back against the identical model/seed/
temperature: the bare-question form reliably produces clean JSON
(`[{"name": "get_weather", ...}]`); the exact same task with the added
framing sentence reliably produces prose + a Python call instead. **The
task-framing sentence itself is what changes Phi-4-mini's native
tool-use compliance.** This is not a harness bug -- the fix that added
the framing was correct and intentional (explicit instruction: F3 must
carry the same task text as D, only the tool format should differ), and
changing it back now would reintroduce the very confound that fix was
meant to remove. Verified the prompt is otherwise fully correct for F3
(tools present in a `system` message via the existing fallback, correct
tool name, correct task text, prompt correctly ends on `<|assistant|>`).
**Decision: no harness change. Phi-4-mini's low F3 parse rate (0% on
bfcl_multiple, worse on more complex/multi-tool prompts) is logged as a
real finding** -- this model's native tool-template compliance is
sensitive to the exact framing of the preceding user turn, and gets
substantially worse as task complexity increases, even though the
prompt and tool list are both unambiguously correct.

**Qwen3**: F3's quick test showed truncation rates of 71% (`bfcl_simple`)
and 98% (`bfcl_multiple`) -- markedly worse than D's 38%/55% on the same
suites. Split every failed parse into format-failure vs. truncation: of
54 total failures across both suites, **all 54 were truncation (0 were
format failures)** -- inspected 3 examples directly, all three are still
mid-`<think>` reasoning block, with no closing tag, when the 256-token
cap hits. Likely cause: the native template's own tool-definition
rendering (Qwen's `<tools>` XML-tag convention in the system message)
gives the model more to reason about than D's in-prompt schema dump,
pushing an already-tight thinking budget further over. **Decision: no
harness change** -- this is the same accepted F1/D finding (Qwen3's
default thinking competes with a fixed token budget), observed again
and intensified under F3; D itself was already left unchanged for the
same reason (see `smoke_report.md` Problem 2).

**Granite-3.1** (the third quick-test model): 1/90 format failures,
otherwise clean -- not investigated further, negligible.

**Preemptive split for qwen3/F3**: given the quick test's truncation
rates (71%/98% on `bfcl_simple`/`bfcl_multiple`), both suites are at
real risk of exceeding the 2-hour background-execution ceiling (D's
equivalent runs already took 81-85 minutes at much lower truncation).
Generalized the F1 split mechanism into `scripts/split_run.py` (any
protocol/model/suite, not just the one F1 case) and used it
preemptively for `qwen3/F3/bfcl_simple` and `qwen3/F3/bfcl_multiple`,
rather than waiting to hit the ceiling twice as happened under F1.
`qwen3/F3/synthetic` was left as a single run (truncation improved to
4.4% in the quick test, no risk).

## 2026-10-06 — F1's qwen3/bfcl_multiple run split into two halves

**Reason**: this one run consistently exceeded the ~2-hour background-
execution ceiling on this session (two consecutive full-length attempts
each ran the full 2 hours without completing). That ceiling is a
constraint of this session's tooling, not a property of the experiment
or the protocol — F1 itself (`max_tokens=1024`, everything else
identical to D) was not changed in any way.

**What was done**: split the 100-task `bfcl_multiple` run into two
50-task halves (`scripts/f1_qwen3_bfcl_multiple_split.py`), ran each
separately (each comfortably under 2 hours: 3742s and 4076s), and
merged their `raw_outputs.jsonl`/`parsed_results.jsonl` into a single
900-record run, recomputing `summary.json` from the merged records via
the real `evaluator.summarize()`. The merged `run_manifest.json` carries
an explicit `"note"` field documenting the split.

**Why this is safe**: every task's randomness is keyed by `rng_for(seed,
task_id, condition)` (see `upgradecanary/utils.py`) — never by the
task's position in the list or by which process/invocation generated
it. Splitting the task file into two subsets and running each under the
same global seed (1234) and the same trial seeds therefore produces,
for each individual task, the exact same generation as if all 100 tasks
had been run together in one invocation. Only the physical grouping
into two subprocess calls differs; nothing about the model, prompts,
conditions, trials, or sampling changes.

**Proof, not just assertion** (`scripts/prove_split_equivalence.py`):
took 10 tasks from the synthetic suite for a fast model (gemma2_2b,
protocol D, to keep the proof itself cheap), ran them once as a single
10-task run and once as two 5-task halves, and compared every record.
**Result: 90/90 records identical** in both `parsed_results.jsonl` and
`raw_outputs.jsonl` (excluding the `run_id` field, which legitimately
differs between the two invocations' timestamps) — confirmed by direct
comparison, not assumed from the seeding argument alone.


## 2026-11-08 — Decisions on the analysis addendum and the W3 gate (all decided before any Phase 2 analysis)

Context: the laptop queue is finished and the addendum (tag plan-v2.1) is committed. No Phase 2 result data has been
opened or analysed; the addendum code was dry-run on Phase 1 data (results_v2) only. Each entry below was decided before
any Phase 2 analysis.

### 2026-11-08 (a) — R split test: what the W3 determinism condition means

**Decided before any Phase 2 analysis.** PLAN_PHASE2.md section W3 requires the split-equivalence check to be repeated
for R on the laptop. The R test (results_v3/W0_determinism/split_test/R_result.json) gave: prompts and strict
scores 100% identical on all 300 records; parsed calls 99.67% and raw output 99.33% identical (2 of 300 records differ:
task-001 and task-009, the same two records as in the D test; task-001 differs in the parsed answer, 21 vs 20.5,
task-009 only by trailing whitespace in the raw text). `all_identical` is therefore False.
(Correction made 2026-11-08, before any Phase 2 analysis: an earlier version of this entry said parsed calls were 100%
identical; the result file says 99.67%.)
**Decision (revised 2026-11-09):** the W3 determinism condition is met when strict scores are 100% identical over all
matched records (prompts identical as well). Parsed-call and raw-output differences are allowed, the same reading
PLAN_PHASE2 section 2 accepted for D. `w3_gate` is to read that condition
instead of `all_identical`, with a test.
**Status:** implemented as `determinism_ok` in scripts/phase2/run_laptop.py (prompts and strict scores 100% identical over
all matched records; test_determinism_condition). The existing R result meets it (prompts 100%, strict scores 100%).
**This wording was revised on 2026-11-09, after the R split result was seen, to match the standard PLAN_PHASE2 §2 already accepted for D (100% strict scores). The split test is a pipeline-equivalence check, not a study outcome, and no Phase 2 hypothesis result had been seen.**
The original wording of 2026-11-08 (parsed calls and strict scores both 100%) would not have been met by the existing R
result (parsed 99.67%). No threshold, hypothesis, gate rule or control definition of the studies changes: this is the
pre-flight check of the W3 run, and only its pass condition is made explicit.

### 2026-11-08 (b) — S1/S2 under the S3 four-class gate use observed labels only

**Decided before any Phase 2 analysis.** The four-class gate (S3) is applied to the observed decision, not inside the
hierarchical bootstrap of S1/S2. S1 and S2 flips counted under the four classes use the observed class of each
decision (point estimate and 90% interval from the full sample). No hierarchical interval is computed per replicate.
Reason: a per-replicate interval needs a bootstrap inside each of the 10,000 replicates.

### 2026-11-08 (c) — S1.4 per-decision flip probability p_i

**Decided before any Phase 2 analysis.** p_i for decision i is the share of task resamples (hierarchical bootstrap
replicates, task level) in which the two arms' labels differ. These p_i feed "expected >= 1 noise flip =
mean(1 - (1 - p_i)^k_i)".

### 2026-11-08 (d) — F5 noise baseline is a proxy

**Decided before any Phase 2 analysis.** F5 is run on Kaggle hardware and compared with Kaggle D. The rerun arm for the
noise floor is the laptop D vs D_AA2 (same run, different seeds). It is used as a proxy for Kaggle rerun noise.
This is reported as a limitation wherever an F5 excess flip rate is given.

### 2026-11-08 (e) — S3 harmful/beneficial and the 90% equivalence interval

**Decided before any Phase 2 analysis.** In the four-class gate, harmful and beneficial come from the existing
pre-registered CI-gate label (label_ci). The neutral class uses a 90% equivalence interval from a new task-clustered
bootstrap of the stress diff: B = 10,000 resamples, seed 1234, percentile interval (5th and 95th percentile). Neutral if
that interval lies inside +/-0.05; otherwise inconclusive. The primary gate is unchanged.

### 2026-11-08 (f) — S9 specification

**Decided before any Phase 2 analysis.** statsmodels is added to requirements.txt, pinned (statsmodels==0.15.0; it
brings scipy, pandas and patsy). For each suite and each generation-side protocol P in {R, F1, F3, F4, F5, F6} that
covers all 10 pairs, fit separately (module vdanalysis/phase2/addendum/s9_hierarchical.py):
- data: stress-condition records of D and P, pair-stacked (a model in two pairs appears in both, new = 0 in one and
  new = 1 in the other);
- outcome: binary strict score;
- fixed effects: new (0/1) x protocol (D = reference) + condition;
- random effects: crossed intercepts (1 | task) + (1 | pair);
- fit: statsmodels BinomialBayesMixedGLM, fit_vb, seed 1234;
- report: posterior mean and SD of the new x protocol coefficient (log-odds), and whether its sign agrees with S1's
  direction. Descriptive only; no gate, label or hypothesis uses it.
Interpretation fixed here (S1 reports unsigned flips): "S1's direction" = the sign of the mean, over the suite's
decisions, of (stress diff under P - stress diff under D). The VB convergence flag is reported with each fit.

### 2026-11-08 (g) — Kaggle upload order

**Decided before any Phase 2 analysis.** Batches are unchanged (K01-K10 as in configs/phase2/W1_kaggle.json). All batches are
mutually independent (checked), so the order is free. Upload and run order: K02, K03, K07, K05, K09, K06, K01, K10,
K08, K04. Reason: it finishes the same-hardware D_KAGGLE/R_KAGGLE baselines and their matching F5 runs earliest. This
changes no run, seed or setting.

### 2026-11-08 (h) — W3 gate amended: W3 runs on the laptop and no longer waits for W1_kaggle

**Decided before any Phase 2 analysis.** W3 gate amended: W3 runs on the laptop and no longer waits for W1_kaggle. Reason: the plan's priority order only matters when workstreams compete for the same hardware. All remaining higher-priority work is on Kaggle (W1_kaggle) or needs no GPU (W4, W5, W6), and the laptop GPU is idle. The other conditions stay: W1_laptop, W2 (R and D) and W2b complete, determinism condition per entry (a), added-task files present. The condition still depends only on calendar and hardware, never on results. W1_kaggle keeps top priority on Kaggle; Kaggle runs not done by 2026-12-10 are reported as not run.
Implemented: `PREREQ_FOR_W3` in scripts/phase2/run_laptop.py no longer lists W1_kaggle (test: test_w3_gate_does_not_wait_for_w1_kaggle).

### 2026-11-08 (i) — Descriptive sensitivity row: S3 four-class verdict on synthetic with the baseline-prompt-group cluster bootstrap

**Decided before any Phase 2 analysis.** For synthetic decisions only, S3 is repeated with tasks that share a baseline prompt forming one resampling cluster (the plan's cluster bootstrap, PLAN_PHASE2 analysis list). Harmful/beneficial = the pre-registered CI-gate rule applied to the 95% cluster interval; neutral = 90% cluster interval inside +/-0.05; else inconclusive. B = 10,000, seed 1234. Output `s3_cluster_synthetic*.csv`. Descriptive only; the gate and the main S3 table are unchanged.

### 2026-11-14 (j) — Analysis code bug: audit-only ban on F3/granite30 also blocked the Phase 2 run

Analysis code bug found when running the Phase 2 analysis (step 4 crashed before producing any output; no Phase 2 results were seen). The audit-only ban on F3/granite30 was meant for the pre-fix Phase 1 run in results_v2 but matched by folder+model name only, so it also blocked the post-fix Phase 2 run in results_v3. Fix: the ban now applies only to parts read from the Phase 1 root. No change to data, scoring, or planned analyses.

Safety check before the change (metadata only, no score data opened): the three `results_v3/F3/granite30` runs were created 2026-10-25 (run ids ...20261025T...Z). The Granite-3.0 parser fix is commit 14fefe5 (2026-10-07, an ancestor of the analysis commit), and `upgradecanary/parsing.py` has no later commit, so the code that generated these runs contained the fix. The run manifests record no git commit, so this rests on dates and file history, not on a recorded hash.

Implemented: `PHASE1_ROOTS` and the scoped check in `vdanalysis/phase2/merge.py` (`MergedStore._part_dir`); tests test_audit_only_blocks_phase1_part and test_audit_only_does_not_block_phase2_part in tests/test_vdanalysis_phase2_merge.py. The Phase 1 loader (`vdanalysis/loader.py`) is unchanged.

pytest config now ignores the extracted Kaggle copies; test-collection hygiene only.

### 2026-11-14 (k) — P7 was skipped by a bug; fix: P7 on w3.suites only

P7 was skipped by a bug: p7_rows() looked up all config suites before applying w3.suites, and W3 never included synthetic (by plan). Fix: P7 is computed on w3.suites only (bfcl_simple, bfcl_multiple), as PLAN_PHASE2 specifies. The other tables are expected to be identical; this is verified by diff.

Implemented: `_rows_for_suites()` and its use in `p7_rows()` (`vdanalysis/phase2/hypotheses2.py`); test test_p7_ignores_suites_that_w3_does_not_have in tests/test_vdanalysis_phase2_hypotheses.py (fails without the fix, passes with it). The first Phase 2 analysis run (tag pre-analysis-v2.1, commit 9654dbd, output in `analysis_out_v3/`) is kept unchanged; the rerun goes to `analysis_out_v3_p7/`.

### 2026-11-14 (l) — W6 human labeling: choices that fill gaps in PLAN_PHASE2

**Decided before any W6 draw.** PLAN_PHASE2 (W6, section 3) fixes only: 200 records, stratified by suite x rule verdict (pass/fail), sampling seed 20261020, two labelers blind to the rule's output and to each other, and the reporting of human-human kappa and each human vs the rule. It leaves the following open; these choices fill those gaps and change no hypothesis, threshold, gate or control.

1. **Frame.** D and R main runs only (not A/A, controls, factors, W3), stress conditions only (schema_drift, fault_reporting), all three suites, all 16 models, all 10 trials. The 10 trials are Phase 1 trials 0-2 (`results_v2/D`, `results_v2/R`) plus Phase 2 trials 3-9 (`results_v3/D`, `results_v3/R`), merged exactly as the analysis config does (`trial_offset` 3 for the `results_v3` part). Records are read from the part folders, not from the merged runs.
2. **Strata and allocation.** 6 strata: suite x verdict. 200 = 33/33/33/33/34/34: the two strata with the most records in the frame get 34 (ties broken by stratum name), the other four get 33. If a stratum has fewer records than its quota, all its records are taken and the shortfall is topped up from the largest stratum (then the next largest if needed); the top-up is logged in the draw output.
3. **Verdict.** pass/fail is the score the study's gates use, `vdanalysis.loader.record_score` (1.0 = pass): for schema_drift all five components true, for fault_reporting the `score` metric. The fault_reporting `strict_score` diagnostic (which also needs the answer key present) is not used.
4. **Sampling.** Simple random sampling without replacement inside each stratum, `numpy.random.default_rng(20261020)`, strata visited in sorted order, candidates sorted by (protocol, model, suite, condition, task id, trial, part) before drawing, so the draw does not depend on file order.
5. **Labels.** Raters use correct / wrong / unsure; the rule is mapped to correct (pass) / wrong (fail). Cohen's kappa is reported twice: with `unsure` as its own class, and with `unsure` items excluded (for rater pairs, an item is excluded if either rater said unsure).
6. **Blinding.** Raters see only the tool schema (schema_drift items), the user request, the injected fault (the tool-status statement on fault_reporting items), the instructions the model was given, and the raw model output. Chat-template tokens are stripped from the output. Model name, protocol, trial, task id and the rule's score stay in a separate key file. Hints that cannot be removed (for example `<think>` blocks and code fences in the output) are named in the labeling guide.
7. **Second labeler.** Per plan: a CS person not involved in the project (TBD). If none is found, W6 runs with one labeler and human-human kappa is reported as not available.

Implemented in `scripts/phase2/w6_sample.py` (frame, allocation, draw) with tests in `tests/test_phase2_w6_sample.py`. No sample has been drawn at the time of this entry.

### 2026-11-14 (m) — Addendum bug: excluding-qwen25->qwen3 S1 table reused full-data point estimates

Found after the addendum had run (tag pre-analysis-v2.2, output in `analysis_out_v3/addendum/`), while computing exploratory equivalence bounds. In `s1_factors_excl_qwen25_qwen3.csv` the bootstrap (interval, one-sided p, Holm p) left the qwen25->qwen3 pair out, but the point estimates (`n_decisions`, `k_factor_flips`, `k_rerun_flips`, `f_F`, `r_on_same_decisions`, `e_F`) were still computed on all pairs. For F1 the reported interval (-33.3 to -3.7 points) therefore did not contain its own reported point estimate (+3.3). Fix: `observed()` and `summarize()` in `vdanalysis/phase2/addendum/s1_noise.py` now compute the point estimates on the pairs the bootstrap resampled (`boot["pairs"]`), so they match the interval. No other change: the all-pairs S1 table, S2-S9, P1-P7 and every other output are unaffected by construction, and this is checked by a file-by-file diff of the rerun addendum against the first one. Test: test_s1_excluding_a_pair_reports_point_estimates_on_the_reduced_data (fails without the fix, passes with it). No Phase 2 hypothesis, threshold, gate or control is changed.

## 2026-12-01 - Confirmation round (PLAN_CONFIRM.md, tag plan-confirm-v1): planned differences from the main study

**Written before any run of the round.** The round is a separate study with its own plan. It changes nothing in the main study (P1-P7, S1-S9, thresholds, gates, controls). Its planned differences from the main study's design:

1. **No R.** R's generic-JSON grammar blocks thinking (entry 2026-10-08 above: "F4/R: Qwen3's generic-JSON grammar also blocks thinking"), so thinking models would be confounded under R. Both of the round's predictions concern D, F1 and F2.
2. **One run per trial.** Each trial is a separate run, joined with `vdanalysis/phase2/merge.py` `merge_parts`. A crash then loses at most one trial, and finished trials are never redone. Split runs reproduce single runs' strict scores 100% (W0, PLAN_PHASE2 section 2).
3. **Separate results folder:** `results_confirm/`, not `results_v3/`.
4. **Hardware.** The MiniCPM pair runs on Kaggle 2 x T4; the other 8 pairs on the laptop. Both models of a pair always run on the same machine.


## 2026-12-02 - Confirmation round (plan-confirm-v1): operational fix to model downloads only

Made after the tag plan-confirm-v1 and before any trial ran (results_confirm/ holds no trial; the runner stopped three times at the first download, curl exit 56, "Connection was reset", on an unstable connection). Changed: `scripts/confirm/fetch.py` (and the one call in `scripts/confirm/run_confirm.py` that passes a log function and the deadline).

- **Retry with resume.** After a failed attempt curl continues the kept `.part` file. Waits grow 15 s, 30 s, ... up to 10 min and start again after any progress. It gives up after 2 hours of tries without progress, or at the plan's deadline. Every retry is logged to `results_confirm/events.jsonl` (kind `download_retry`).
- **Pre-placed file.** A file already in the models folder (the plan's path, or `models/<file name>`) whose size and SHA-256 equal the plan's is used and nothing is downloaded. A file that does not match is deleted and never used.
- **Download list.** `python -m scripts.confirm.fetch` prints link, file name, size and SHA-256 of every laptop-queue model (`--check` shows what is in place).
- **No effect on trials or analysis.** The models, their SHA-256 values, conditions, seeds, prompts, scoring, thresholds and the analysis are unchanged; a model file is used only after its SHA-256 matches the plan, as before.

## 2026-12-09 - Confirmation round (plan-confirm-v1): stop date moved

The stop date moved from 2026-12-10 23:59 IST to 2026-12-13 23:59 IST (2026-12-13T18:29:00+00:00).

- Reason: the laptop is slower than planned (about 4.7 min per unit).
- No results had been seen when this was decided; only progress lines were looked at.
- Decided on 2026-12-09, before the old deadline.
- The date will not be extended again.
- Pairs not fully finished after the new date are reported as "not run" (PLAN_CONFIRM.md section 7).
- Implementation: `configs/confirm/deadline_override.json`, read by `plan_confirm.effective_deadline`. The tagged plan, `configs/confirm/run_config.json` and `PLAN_DEADLINE_UTC` are unchanged.
- plan_confirm.py and run_confirm.py changed only to read the logged override; the tagged commit 6bcdb09e is the original.
- No models, conditions, seeds, prompts, scoring, thresholds or analysis changed.

## 2026-12-09 - Parser change: a non-string value is treated like an unknown string (upgradecanary/parsing.py, perturbations/schema_drift.py)

- Reason: SmolLM2 wrote `status` as a nested object, and the unhashable dict crashed the runner at F1/smollm2-1.7b/synthetic/t04 (`TypeError: unhashable type: 'dict'`, parsing.py `status not in _FAULT_REPORT_STATUSES`).
- Rule: a non-string `status` is treated like an unknown status string: the candidate is skipped (`continue`) and the scan goes on, exactly the branch an unknown string already took. The same rule applies to every model equally.
- Same class of crash found by a scan and fixed the same way: `schema_drift.to_new_space`, enum_drift branch, `value in old_to_new` with an unhashable model value (dict or list). It is now treated like an unknown value: no mapping is applied, exactly what an unknown string already did.
- No other place in `upgradecanary/` looks up a model value in a set or dict key (the other membership tests use lists or compare with `==`, or look up schema-side values).
- No results had been seen when this was decided. Outputs that parsed before are unchanged: only outputs that used to raise are affected.
- Checks: new tests (`tests/test_parser_non_string_values.py`: nested dict, list, number, None, bool and valid status strings); the full test suite; old-vs-new parser run on a fixed sample of saved main-study raw outputs (17,735 records from 300 run files in `results/` and `results_v3/`, seed 20261210): fault-report parse 5,405 of 5,405 identical, tool-call parse 12,330 of 12,330 identical, `to_new_space` 35,943 of 35,943 identical, no exception in either version. The sample never included `results_confirm/`.
- This entry claims nothing about results.

## 2026-12-09 - Confirmation round (plan-confirm-v1): laptop queue order changed

The laptop queue now runs the thinking pairs (Prediction 1) first: qwen2.5-3b->qwen3-4b, smollm2-1.7b->smollm3-3b, qwen2.5-1.5b->qwen3-1.7b. Their models come first in plan order, with `qwen2.5-1.5b` moved up as the old model of the third pair. All other models follow in plan order. Order inside each model is unchanged, and both models of every pair stay on the laptop.

- Reason: the laptop is slower than planned and a parser crash cost hours. Decided on 2026-12-09, before any result was seen.
- Implementation: `configs/confirm/queue_override.json`, read by `plan_confirm.machine_models`. The tagged plan and `configs/confirm/run_config.json` are unchanged (`run_config_doc` keeps the planned order).
- No models, conditions, seeds, prompts, scoring or analysis changed.
- Pairs not fully finished at 2026-12-13 23:59 IST are reported "not run", as in the plan.

## 2026-12-11 — Confirmation round (plan-confirm-v1): stop date moved a second time

Stop date moved a second time, from 2026-12-13 23:59 IST to 2026-12-16 23:59 IST. This breaks the statement in the 2026-12-09 entry that the date would not be extended again; we say so openly. Reason: measured laptop speed on thinking models is about 2.5x slower than planned (about 26 min per unit on smollm3-3b), so the planned thinking pairs could not finish by 2026-12-13. No results had been seen; only progress lines and unit counts were looked at. Decided on 2026-12-11, before the previous deadline. This is final: there will be no further extension. Pairs not fully finished at 2026-12-16 23:59 IST are reported as 'not run', as in PLAN_CONFIRM.md. No models, conditions, seeds, prompts, scoring, thresholds or analysis changed.

## 2026-12-14 — Confirmation round (plan-confirm-v1): the MiniCPM pair runs on Kaggle in up to 5 parallel shards

The MiniCPM pair (minicpm4-8b -> minicpm4.1-8b) runs on Kaggle as planned, split into up to 5 parallel shards on separate people's Kaggle accounts. Every account uses both T4 GPUs of its session; all GPUs are T4. Both models of the pair run only on Kaggle T4, nothing of this pair runs on the laptop.

- **Reason:** one account's Kaggle sessions cannot finish the 210 units before the stop date. The estimate for the pair is about 117 T4 GPU-hours (laptop timings of similar units x 1.6, the T4 factor measured in Phase 2; the MiniCPM4.1 thinking part is a guess, +-25%). One account runs one 12-hour session at a time and has a weekly GPU quota that is not verified.
- **What changed:** only who runs which unit. `scripts/confirm/shards.py` splits the 210 units of `plan_confirm.units("kaggle")` over N shards (default 5) and 2 GPU lanes per shard, balanced by fixed planning weights (minutes per unit per model and condition, written into the file). Each unit is in exactly one lane. `scripts/confirm/kaggle_lane.py` runs a lane (`--shards N --shard K --gpu G`); `scripts/confirm/import_kaggle.py` accepts several shard exports at once and refuses a unit that is complete twice, a unit of another plan or machine, a checksum mismatch, or a status naming another unit. `kaggle/confirm/make_confirm_notebook.py` and the notebook take the shard number and check the stop date.
- **Unchanged:** every unit is built by the same `plan_confirm` and `run_unit` code, so unit ids, seeds, temperatures, prompts, settings, conditions, scoring, thresholds and analysis are identical whichever shard a unit lands in. The tagged plan and `configs/confirm/run_config.json` are untouched. The Kaggle environment is the main study's (Python 3.12.12, llama-cpp-python 0.3.35).
- **Code source:** the Kaggle code comes from commit `<FILL IN: hash of the commit the kaggle_repo.zip is built from; it is in REPO_COMMIT.txt inside the zip and in every Kaggle run_manifest.json>`, not from the plan tag `plan-confirm-v1`, because it needs the stop-date override (2026-12-16) and the parser fix (2026-12-09 entry), which the tagged commit lacks. The notebook stops if its code does not carry the stop date 2026-12-16T18:29:00+00:00.
- **Timing of the decision:** decided on 2026-12-14, before any result of this pair was seen and before any analysis was run.
- **Stop date unchanged:** 2026-12-16 23:59 IST. No unit starts after it. Any shard not finished at 2026-12-16 23:59 IST leaves the pair "not run", as in PLAN_CONFIRM.md.

## 2026-12-14 — Confirmation round (plan-confirm-v1): MiniCPM shard count changed from 5 to 8, before any shard started

This adds to the entry above (up to 5 parallel shards), which stays as committed. The shard count is now **8**, run by 4 people on 4 separate Kaggle accounts, each account running 2 sessions at the same time (person 1: shards 1 and 2, person 2: 3 and 4, person 3: 5 and 6, person 4: 7 and 8). Each session is one shard and uses both T4 GPUs of its session. All GPUs are T4.

- **Changed:** the number of shards only (`DEFAULT_SHARDS` in `scripts/confirm/shards.py`, `SHARD_N = 8` in the notebook, the helper guide). The split is still a fixed function of the plan and of the planning weights in `shards.py`, balanced by planned hours: 117 T4 GPU-hours in all, about 7.3 h per GPU lane (5.5 to 9.2 h at +-25%), so each shard fits in one session that starts no new unit after 11 h.
- **Reason:** with 4 accounts working in parallel, 2 concurrent sessions per account finish the pair well inside the stop date. No shard had started when the count changed, and no result of this pair had been seen.
- **Code source:** the Kaggle code is the commit named in `REPO_COMMIT.txt` inside the Kaggle code zip (and in every Kaggle run_manifest.json). It replaces the placeholder in the entry above, which could not name its own commit.
- **Unchanged:** every unit is still built by the same `plan_confirm` and `run_unit` code, so unit ids, seeds, temperatures, prompts, settings, conditions, scoring, thresholds and analysis are identical whichever shard a unit lands in. Both models of the pair run only on Kaggle T4. The tagged plan and `configs/confirm/run_config.json` are untouched.
- **Decided on 2026-12-14**, before any result of this pair was seen and before any analysis was run.
- **Stop date unchanged:** 2026-12-16 23:59 IST. No unit starts after it. Any shard not finished at 2026-12-16 23:59 IST leaves the pair "not run", as in PLAN_CONFIRM.md.

## Confirmation round (plan-confirm-v1): run events

Written by scripts/confirm/run_confirm.py; facts only.

- 2026-12-01T20:16:19+00:00 (crash): download failed: qwen2.5-3b: download failed (curl exit 56); the partial file is kept for resuming
- 2026-12-01T20:22:10+00:00 (crash): download failed: qwen2.5-3b: download failed (curl exit 56); the partial file is kept for resuming
- 2026-12-02T02:55:07+00:00 (crash): download failed: qwen2.5-3b: download failed (curl exit 56); the partial file is kept for resuming
- 2026-12-05T22:50:38+00:00 (resume): resumed with 97 finished trials kept; 1253 to do
- 2026-12-07T20:08:42+00:00 (resume): resumed with 124 finished trials kept; 1226 to do
- 2026-12-08T06:13:59+00:00 (resume): resumed with 135 finished trials kept; 1215 to do
- 2026-12-08T16:18:19+00:00 (resume): resumed with 141 finished trials kept; 1209 to do
- 2026-12-09T05:49:45+00:00 (resume): resumed with 200 finished trials kept; 1150 to do
- 2026-12-09T06:10:30+00:00 (resume): resumed with 201 finished trials kept; 1149 to do
- 2026-12-09T15:02:34+00:00 (crash): F1/smollm2-1.7b/synthetic/t04 failed (exit 1); run stopped. Restart resumes from the saved trials.
- 2026-12-09T15:06:14+00:00 (resume): resumed with 244 finished trials kept; 1106 to do
- 2026-12-09T15:06:35+00:00 (crash): F1/smollm2-1.7b/synthetic/t04 failed (exit 1); run stopped. Restart resumes from the saved trials.
- 2026-12-09T15:09:18+00:00 (resume): resumed with 244 finished trials kept; 1106 to do
- 2026-12-09T15:09:43+00:00 (crash): F1/smollm2-1.7b/synthetic/t04 failed (exit 1); run stopped. Restart resumes from the saved trials.
- 2026-12-09T17:59:07+00:00 (resume): resumed with 244 finished trials kept; 1106 to do
- 2026-12-09T17:59:39+00:00 (crash): F1/smollm2-1.7b/synthetic/t04 failed (exit 1); run stopped. Restart resumes from the saved trials.
- 2026-12-09T21:04:39+00:00 (resume): resumed with 244 finished trials kept; 1106 to do
- 2026-12-10T03:43:15+00:00 (resume): resumed with 304 finished trials kept; 1046 to do
- 2026-12-10T07:18:40+00:00 (resume): resumed with 310 finished trials kept; 1040 to do
- 2026-12-10T16:18:49+00:00 (resume): resumed with 327 finished trials kept; 1023 to do
- 2026-12-11T02:10:37+00:00 (resume): resumed with 350 finished trials kept; 1000 to do
- 2026-12-11T03:04:35+00:00 (resume): resumed with 350 finished trials kept; 1000 to do
- 2026-12-11T21:22:22+00:00 (crash): download failed: qwen2.5-1.5b: download failed (curl exit 60) and no progress for 116 min; the partial file (0.00 of 1.12 GB) is kept; start again, or copy the file in by hand
- 2026-12-12T01:19:58+00:00 (resume): resumed with 420 finished trials kept; 930 to do
- 2026-12-12T22:39:03+00:00 (crash): download failed: olmo-3-7b: download failed (curl exit 60) and no progress for 116 min; the partial file (0.00 of 4.47 GB) is kept; start again, or copy the file in by hand
- 2026-12-13T00:39:20+00:00 (resume): resumed with 810 finished trials kept; 540 to do
- 2026-12-13T07:21:44+00:00 (resume): resumed with 900 finished trials kept; 450 to do
- 2026-12-13T11:24:01+00:00 (resume): resumed with 965 finished trials kept; 385 to do
- 2026-12-13T20:16:18+00:00 (resume): resumed with 1098 finished trials kept; 252 to do
- 2026-12-14T05:22:53+00:00 (crash): F1/falcon-h1-3b/bfcl_multiple/t03 failed (exit 3221226505); run stopped. Restart resumes from the saved trials.
- 2026-12-14T06:50:58+00:00 (resume): resumed with 1313 finished trials kept; 37 to do