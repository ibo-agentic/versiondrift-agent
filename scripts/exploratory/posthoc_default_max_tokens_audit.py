"""POST HOC / descriptive — not pre-registered. Audit of default output-length limits in common LLM evaluation and serving tools.

    python -m scripts.exploratory.posthoc_default_max_tokens_audit [--src C:/kx/src]

Reads shallow clones of each tool at a pinned tag or commit (made outside this repo, default folder C:/kx/src/<name>) with `git show <sha>:<path>`,
re-checks that every cited line contains the text the table relies on, and writes
    analysis/exploratory/POSTHOC_default_max_tokens_audit.md   (the table, links to the exact commit lines, caveats)
    analysis/exploratory/POSTHOC_default_max_tokens_audit.json (the verified citations)
Nothing in this repository other than those two files is written; no result, config or pre-registered code is read or changed except the
POSTHOC_A_cutoff_rates.csv written by posthoc_confirm_cutoff.py (used for the "our own data" line).
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess

from ._common import REPO_ROOT

OUT = REPO_ROOT / "analysis" / "exploratory"
H = "POST HOC / descriptive — not pre-registered"

# name: (GitHub slug, folder, pin label, commit)
REPOS = {
    "lm-eval": ("EleutherAI/lm-evaluation-harness", "lm-eval", "tag v0.4.13", "ddd67220430a2470529f25fd5c05a576ca1057a0"),
    "bfcl": ("ShishirPatil/gorilla", "gorilla", "default branch, commit of 2026-03-23 (no release tag matches BFCL's own tag pattern)", "6ea57973c7a6097fd7c5915698c54c17c5b1b6c8"),
    "llama-cpp-python": ("abetlen/llama-cpp-python", "llama-cpp-python", "tag v0.3.35 (the version installed here and on Kaggle)", "3691546f1c9e0c1bf93323dff02230bd959cf562"),
    "llama.cpp": ("ggml-org/llama.cpp", "llama.cpp", "tag b13298 (latest build tag when checked)", "4b6414fa9998281026348a5c3fd5410dd025c09f"),
    "llama.cpp-bundled": ("ggml-org/llama.cpp", "llama.cpp", "commit bundled in llama-cpp-python v0.3.35 (vendor/llama.cpp)", "4df29be4f4c3673f428170fda944a5b19f743bb8"),
    "vllm": ("vllm-project/vllm", "vllm", "tag v0.35.0", "4cc0dd4cb95e7cbe783e2532778520cfda95b914"),
    "ollama": ("ollama/ollama", "ollama", "tag v0.40.22", "e6d2dbc2842c67bbb5d5c3fa84139e7c226fe694"),
    "transformers": ("huggingface/transformers", "transformers", "tag v5.27.1", "7c10499824af65dad91c0f7e0122ab6282d5994c"),
    "inspect_ai": ("UKGovernmentBEIS/inspect_ai", "inspect_ai", "tag 0.3.297", "675c9e08b0f8187651ff6aad04cbdfbc55f8ddd7"),
    "inspect_evals": ("UKGovernmentBEIS/inspect_evals", "inspect_evals", "default branch HEAD when checked", "4a585c76ec67397e99b6331ef4aad1dd2060bb74"),
    "opencompass": ("open-compass/opencompass", "opencompass", "tag 0.5.5", "6288ea0db61150b6c2c1e37c01808fef66748e8c"),
    "helm": ("stanford-crfm/helm", "helm", "tag v0.5.16", "ef439fc94e58568fd1274d5c07ceb1b711360a55"),
    "openai-openapi": ("openai/openai-openapi", "openai-openapi", "default branch HEAD when checked (the spec has no tags)", "1d9bb02cf6e1893cd7a4cd09ee4f2a18d5425547"),
}

# (repo key, path, hint line, text the line must contain, tool label, default, applies to, risk, note)
# risk: "YES" (< ~1,000 tokens, or a context window too small to hold a long thought), "BORDERLINE", "NO"
CITES = [
    ("lm-eval", "lm_eval/defaults.py", 6, "DEFAULT_MAX_GEN_TOKS = 256", "lm-evaluation-harness (library constant)", "256", "generation kwargs of generate_until tasks that do not set `max_gen_toks`", "YES", ""),
    ("lm-eval", "lm_eval/models/huggingface.py", 629, "return 256", "lm-evaluation-harness, HF backend (`--model hf`)", "256", "`max_gen_toks` property: generate_until requests without their own `max_gen_toks`", "YES", ""),
    ("lm-eval", "lm_eval/models/api_models.py", 124, "max_gen_toks: int = 256", "lm-evaluation-harness, API backends (`local-completions`, `local-chat-completions`, `openai-*`)", "256", "constructor default; sent as `max_tokens` (openai_completions.py:75)", "YES", ""),
    ("lm-eval", "lm_eval/models/vllm_causallms.py", 76, "max_gen_toks: int = 256", "lm-evaluation-harness, vLLM backend (`--model vllm`)", "256", "constructor default, used as `SamplingParams(max_tokens=...)`", "YES", ""),
    ("lm-eval", "lm_eval/tasks/acpbench/boolq_cot_2shot/_boolq_cot_2shot_yaml", 24, "max_gen_toks: 1024", "lm-evaluation-harness, example task override", "task-specific (1024 here)", "220 task files set their own `max_gen_toks` (values from 3 to 32,768; 2,048 in 65 files, 1,024 in 27); the 256 default applies to the rest", "VARIES", ""),
    ("bfcl", "berkeley-function-call-leaderboard/bfcl_eval/model_handler/local_inference/base_oss_handler.py", 334, "4096,", "BFCL (gorilla repo), locally served open-source models", "min(4096, context - prompt - 2)", "`_query_prompting`: `completions.create(max_tokens=leftover_tokens_count)` to a vLLM/SGLang server", "NO", "Capped at 4,096; only a prompt that nearly fills the context lowers it (the code requests 1,000 if the prompt already exceeds the context)."),
    ("bfcl", "berkeley-function-call-leaderboard/bfcl_eval/model_handler/local_inference/base_oss_handler.py", 350, "max_tokens=leftover_tokens_count", "BFCL (gorilla repo), locally served open-source models (the request)", "(same value)", "the line that sends it", "NO", ""),
    ("bfcl", "berkeley-function-call-leaderboard/bfcl_eval/model_handler/api_inference/claude.py", 70, "return 64000", "BFCL, Claude API handlers", "64,000 (required by the API)", "`_get_max_tokens()`", "NO", ""),
    ("bfcl", "berkeley-function-call-leaderboard/bfcl_eval/model_handler/api_inference/qwen.py", 254, "'max_tokens': 16384", "BFCL, Qwen API handler (thinking variants)", "16,384", "request settings of the Qwen API models", "NO", ""),
    ("bfcl", "berkeley-function-call-leaderboard/bfcl_eval/model_handler/api_inference/openai_completion.py", 72, "self.client.chat.completions.create(**kwargs)", "BFCL, OpenAI API handler (and the other API handlers)", "not set by BFCL: the provider's own default", "no `max_tokens` / `max_completion_tokens` / `max_output_tokens` appears in `api_inference/*.py` except claude.py and qwen.py (grep)", "NO", "Whatever the provider applies; for OpenAI chat the spec documents no default (null)."),
    ("llama-cpp-python", "llama_cpp/llama.py", 1819, "max_tokens: Optional[int] = 16", "llama-cpp-python, `Llama.create_completion`", "16", "text completion", "YES", ""),
    ("llama-cpp-python", "llama_cpp/llama.py", 1916, "max_tokens: Optional[int] = 16", "llama-cpp-python, `Llama.__call__`", "16", "text completion", "YES", ""),
    ("llama-cpp-python", "llama_cpp/llama.py", 2020, "max_tokens: Optional[int] = None", "llama-cpp-python, `Llama.create_chat_completion`", "None = until the context is full", "chat completion (the API our study used)", "YES", "None means `n_ctx - prompt` (llama.py:1349-1351), and `Llama(n_ctx=...)` defaults to 512 (llama.py:75), so with default settings a thinking model has well under 512 tokens."),
    ("llama-cpp-python", "llama_cpp/llama.py", 1351, "max_tokens = self._n_ctx - len(prompt_tokens)", "llama-cpp-python, None / <= 0 handling", "n_ctx - prompt tokens", "all completion calls", "", ""),
    ("llama-cpp-python", "llama_cpp/llama.py", 75, "n_ctx: int = 512", "llama-cpp-python, `Llama.__init__`", "n_ctx = 512", "context size default", "", ""),
    ("llama-cpp-python", "llama_cpp/server/types.py", 118, "default=16", "llama-cpp-python OpenAI-compatible server, `/v1/completions`", "16", "request model default", "YES", ""),
    ("llama-cpp-python", "llama_cpp/server/types.py", 213, "default=None", "llama-cpp-python OpenAI-compatible server, `/v1/chat/completions`", "None (\"Defaults to inf\")", "request model default", "NO", "Limited by the server's n_ctx."),
    ("llama.cpp", "common/common.h", 483, "n_predict             =    -1", "llama.cpp / llama-server (b13298)", "-1 = no limit", "`n_predict` (and OpenAI `max_tokens` is mapped to it)", "NO", "Limited by the context size (`n_ctx` = 0 means the model's trained context, common.h:484)."),
    ("llama.cpp", "tools/server/server-context.cpp", 2104, "slot.n_predict_max = task.params.n_predict != -1 ? task.params.n_predict : params_base.n_predict;", "llama-server (b13298), per-request vs global limit", "request value, else the global -1", "the server's resolution rule", "", ""),
    ("llama.cpp-bundled", "common/common.h", 441, "n_predict             =    -1", "llama.cpp commit bundled in llama-cpp-python v0.3.35", "-1 = no limit", "same default in the commit our llama-cpp-python build contains", "NO", ""),
    ("vllm", "vllm/entrypoints/openai/completion/protocol.py", 68, "max_tokens: int | None = 16", "vLLM OpenAI server, `/v1/completions`", "16", "request model default", "YES", ""),
    ("vllm", "vllm/entrypoints/openai/chat_completion/protocol.py", 271, "max_tokens: int | None = Field(", "vLLM OpenAI server, `/v1/chat/completions`", "None -> the rest of the context (max_model_len - prompt)", "request model default; resolved by `get_max_tokens` (api_utils.py:234)", "NO", "If the model repo has a generation_config.json that sets max_new_tokens, that value becomes the default (api_utils.py:249-252, default_sampling_params); not checked per model."),
    ("vllm", "vllm/entrypoints/serve/utils/api_utils.py", 251, "model_max_tokens = max_model_len - input_length", "vLLM, how an unset `max_tokens` is resolved", "min(max_model_len - prompt, max_tokens or generation-config value, ...)", "chat and completions requests", "", ""),
    ("vllm", "vllm/sampling_params.py", 337, "max_tokens: int | None = 16", "vLLM offline `SamplingParams`", "16", "`LLM.generate` without explicit sampling params", "YES", ""),
    ("ollama", "api/types.go", 1350, "NumPredict: -1,", "Ollama, `DefaultOptions()`", "-1 = generate until a stop condition", "`num_predict` of /api/generate and /api/chat", "NO", "Bounded by the context window (num_ctx) and at most 10 x num_ctx (llm/llama_server.go:81, 124-135)."),
    ("ollama", "envconfig/config.go", 350, "default: 4k/32k/256k based on VRAM", "Ollama, default context length", "4k / 32k / 256k by VRAM", "`num_ctx` default", "BORDERLINE", "On a small-VRAM machine the 4k window must hold the prompt and the whole reasoning."),
    ("transformers", "src/transformers/generation/configuration_utils.py", 616, "\"max_length\": 20", "Hugging Face transformers `generate()` / GenerationConfig", "max_length 20 total tokens (i.e. 20 new tokens: utils.py:2075-2077); `max_new_tokens` is None", "`model.generate()` without `max_new_tokens` or a model generation_config", "YES", "A model repo's own generation_config.json can override this."),
    ("transformers", "src/transformers/generation/utils.py", 2075, "by default let's always generate 20 new tokens", "transformers, where the default is applied", "20 new tokens", "`generate()`", "YES", ""),
    ("inspect_ai", "src/inspect_ai/model/_generate_config.py", 230, "max_tokens: int | None = Field(default=None)", "inspect_ai, `GenerateConfig.max_tokens`", "None (\"model specific\")", "all tasks without `--max-tokens`", "DEPENDS", ""),
    ("inspect_ai", "src/inspect_ai/model/_model.py", 1257, "config.max_tokens = self.api.max_tokens()", "inspect_ai, provider fallback", "the provider's `max_tokens()`", "applied when the config has no max_tokens", "", ""),
    ("inspect_ai", "src/inspect_ai/_util/constants.py", 11, "DEFAULT_MAX_TOKENS = 2048", "inspect_ai, constant", "2,048", "used by the HF, Azure AI, Cloudflare and Groq providers (`max_tokens()` returns it)", "NO", "The openai-compatible / vLLM / llama-cpp-python / Ollama providers define no `max_tokens()` default (grep: none in those files), so the server's own default applies."),
    ("inspect_ai", "src/inspect_ai/model/_providers/hf.py", 474, "return DEFAULT_MAX_TOKENS", "inspect_ai, local Hugging Face provider", "2,048", "`hf/...` models", "NO", ""),
    ("inspect_evals", "src/inspect_evals/bfcl/bfcl.py", 1, "", "inspect_evals BFCL task (separate repo from inspect_ai)", "no max_tokens set in `inspect_evals/bfcl/` (grep)", "inherits inspect_ai: provider / server default", "DEPENDS", ""),
    ("opencompass", "opencompass/tasks/openicl_infer.py", 126, "self._set_default_value(inferencer_cfg, 'max_out_len',", "OpenCompass, how the limit is chosen", "dataset config's inferencer `max_out_len`, else the model config's `max_out_len`", "all generation datasets", "VARIES", "Dataset configs: 512 (149 files), 1024 (63), 50 (43), 2048 (35), 64 (17), 8192 (15), 4096 (11); model configs: 1024 (294), 100 (82), 4096 (63), 2048 (34), 131072 (24); Qwen3 lmdeploy configs use 32,000-131,072."),
    ("opencompass", "opencompass/openicl/icl_inferencer/icl_chat_inferencer.py", 137, "max_out_len: int = 512", "OpenCompass `ChatInferencer` (used by T-Eval, the tool-use benchmark)", "512 in the class signature, but overridden in a normal OpenCompass run", "T-Eval dataset configs give `ChatInferencer` no `max_out_len`; `openicl_infer.py:126` then sets it from the model config (None if the model config has none), so the 512 applies only when the class is built directly", "DEPENDS", "The effective T-Eval limit is the model config's `max_out_len` (1,024 in most model configs, 32,000+ for Qwen3 lmdeploy configs)."),
    ("opencompass", "opencompass/models/openai_api.py", 230, "max_out_len: int = 512", "OpenCompass OpenAI-compatible model class", "512", "`generate()` default when no limit is passed", "YES", ""),
    ("helm", "src/helm/common/request.py", 42, "max_tokens: int = 100", "HELM, `Request.max_tokens`", "100", "any request that does not set it", "YES", ""),
    ("helm", "src/helm/benchmark/adaptation/adapter_spec.py", 123, "max_tokens: int = 100", "HELM, `AdapterSpec.max_tokens`", "100", "scenarios whose run spec does not set it; run specs set their own (e.g. 100, 512, 50, 1, 16, 256 in `run_specs/`)", "YES", ""),
    ("openai-openapi", "openapi.yaml", 49521, "default: 16", "OpenAI API spec, legacy `/v1/completions` `max_tokens`", "16", "legacy completions", "YES", ""),
    ("openai-openapi", "openapi.yaml", 48924, "max_tokens:", "OpenAI API spec, chat completions `max_tokens` (deprecated)", "no default documented (null)", "chat completions; `max_completion_tokens` (line 48704) also has no default", "NO", "No cap is documented; the model's own maximum applies."),
]


def show(src, key, path, sha):
    folder = REPOS[key][1]
    r = subprocess.run(["git", "-C", f"{src}/{folder}", "show", f"{sha}:{path}"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"{key}:{path}: {r.stderr.strip()}")
    return r.stdout.splitlines()


def locate(lines, hint, text):
    if not text:
        return hint
    for off in sorted(range(-25, 26), key=abs):
        i = hint - 1 + off
        if 0 <= i < len(lines) and text in lines[i]:
            return i + 1
    raise SystemExit(f"text not found near line {hint}: {text!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", default="C:/kx/src")
    a = ap.parse_args()
    cache, rows = {}, []
    for key, path, hint, text, tool, default, applies, risk, note in CITES:
        slug, folder, pin, sha = REPOS[key]
        if (key, path) not in cache:
            cache[(key, path)] = show(a.src, key, path, sha)
        line = locate(cache[(key, path)], hint, text)
        if key == "inspect_evals" and path.endswith("bfcl.py"):
            line = None
        url = f"https://github.com/{slug}/blob/{sha}/{path}" + (f"#L{line}" if line else "")
        rows.append({"tool": tool, "repo": slug, "pin": pin, "commit": sha, "path": path, "line": line, "url": url, "default": default,
                     "applies_to": applies, "thinking_risk": risk, "note": note, "line_text": cache[(key, path)][line - 1].strip() if line else ""})
    # absence checks quoted in the report (re-run here so the statements are reproducible)
    def grep(key, pattern, subdir=""):
        r = subprocess.run(["git", "-C", f"{a.src}/{REPOS[key][1]}", "grep", "-n", "-E", pattern, REPOS[key][3], "--", subdir or "."], capture_output=True, text=True, encoding="utf-8")
        return [x for x in r.stdout.splitlines() if x]
    checks = {
        "bfcl api handlers setting a max token argument (files)": sorted({x.split(":")[1] for x in grep("bfcl", r"max_tokens|max_completion_tokens|max_output_tokens|num_predict", "berkeley-function-call-leaderboard/bfcl_eval/model_handler/api_inference")}),
        "inspect_evals/bfcl lines mentioning max_tokens|max_new|GenerateConfig": grep("inspect_evals", r"max_tokens|max_new|GenerateConfig", "src/inspect_evals/bfcl"),
        "lm-eval task yaml with tool_call|function_call|tools:": grep("lm-eval", r"tool_call|function_call|^tools:", "lm_eval/tasks")[:5],
        "helm python files mentioning bfcl|function_call|tool_call": sorted({x.split(":")[1] for x in grep("helm", r"bfcl|function_call|tool_call", "src/helm")}),
        "opencompass dataset configs named like bfcl": [x for x in subprocess.run(["git", "-C", f"{a.src}/opencompass", "ls-tree", "--name-only", REPOS["opencompass"][3], "opencompass/configs/datasets/"], capture_output=True, text=True).stdout.split() if "bfcl" in x.lower()],
        "inspect_ai providers defining max_tokens() (files)": sorted({x.split(":")[1].split("/")[-1] for x in grep("inspect_ai", r"def max_tokens\(", "src/inspect_ai/model/_providers")}),
    }
    # our own data
    own = []
    with open(OUT / "POSTHOC_A_cutoff_rates.csv", encoding="utf-8") as fh:
        next(fh)
        data = list(csv.DictReader(fh))

    def rng(model, cond):
        v = [float(r["cut_off_rate"]) for r in data if r["model"] == model and r["condition"] == cond]
        return f"{100 * min(v):.1f}% to {100 * max(v):.1f}%"
    for m in ("qwen3-4b", "qwen3-1.7b", "smollm3-3b", "minicpm4.1-8b", "qwen3"):
        own.append((m, rng(m, "D"), rng(m, "F1")))

    (OUT / "POSTHOC_default_max_tokens_audit.json").write_text(json.dumps({"_title": H, "repos": {k: dict(zip(("repo", "folder", "pin", "commit"), v)) for k, v in REPOS.items()},
                                                                         "citations": rows, "absence_checks": checks}, indent=1), encoding="utf-8")

    def link(r):
        return f"[{r['path'].split('/')[-1]}:{r['line']}]({r['url']})" if r["line"] else f"[{r['path']}]({r['url']})"

    tbl = [r for r in rows if r["thinking_risk"]]
    risk_txt = {"YES": "**Yes**", "NO": "No", "BORDERLINE": "Borderline", "VARIES": "Depends on the task (512 = yes; 1,024 = borderline)", "DEPENDS": "Depends on the provider/server"}
    L = [f"# {H}: default output-token limits in common LLM evaluation and serving tools\n",
         f"**{H}.** Descriptive audit; no verdict, gate or pre-registered result is touched. Each default below was read from the source at a pinned tag or commit (listed in section 4) with `git show <commit>:<path>`; "
         "`scripts/exploratory/posthoc_default_max_tokens_audit.py` re-checks that every cited line contains the quoted text. Where the source did not say, the table says so. "
         "Qwen3-style thinking models are \"at risk\" when the limit is under about 1,000 tokens.\n",
         "## Summary in plain words\n",
         "- **Cut off a thinking model's reasoning by default (limit under ~1,000 tokens, or no usable room):**",
         "  - **lm-evaluation-harness**: 256 new tokens for any generation task that does not set its own (HF, vLLM and API backends alike). 220 task files do override it, so the 256 applies to the rest, not to every task.",
         "  - **llama-cpp-python**: `create_completion` and `__call__` default to 16 tokens, and the OpenAI-style server's `/v1/completions` too. `create_chat_completion` has no cap, but `n_ctx` defaults to 512, so the prompt plus the reasoning must fit in 512 tokens: in practice a cut-off.",
         "  - **vLLM**: `/v1/completions` and offline `SamplingParams` default to 16 tokens. (`/v1/chat/completions` has no cap, the rest of the context.)",
         "  - **Hugging Face transformers** `generate()`: 20 new tokens when neither `max_new_tokens` nor a model generation config sets it.",
         "  - **HELM**: 100 tokens (`Request` and `AdapterSpec`); run specs set their own, often 100, 50, 16 or 1, sometimes 256 or 512.",
         "  - **OpenCompass**: no single default: the dataset config's `max_out_len` wins, else the model config's. Dataset configs most often use 512 (149 files) or 1,024 (63); model configs mostly 1,024 (294), 100 (82) or 4,096 (63), and Qwen3 lmdeploy configs 32,000+. So 512-token datasets cut off, 1,024 is borderline.",
         "  - **OpenAI legacy `/v1/completions`** (spec) and any wrapper of it: 16.",
         "- **Borderline:** Ollama's default context window is 4k on small-VRAM machines (no output cap, but prompt and reasoning share 4k).",
         "- **Not cut off by a default output cap:** llama.cpp server and Ollama (`n_predict` / `num_predict` = -1, i.e. until the context is full), vLLM and llama-cpp-python-server chat endpoints (rest of the context), OpenAI chat (no documented default), inspect_ai (None, or 2,048 for the providers listed), and BFCL for local models (up to 4,096) and for the API models it supports (e.g. 64,000 for Claude, 16,384 for the Qwen API).",
         "- **Tool-calling evaluations specifically:** BFCL (4,096 for local open models, 64,000/16,384 for two API handlers, provider default for the rest); no tool-calling task was found in lm-evaluation-harness, inspect_ai core, or HELM; inspect_evals' BFCL task sets no limit (provider default applies); OpenCompass' T-Eval takes the model config's `max_out_len` (its class default of 512 is overridden). See section 2.",
         "- **Our setup:** a 256-token budget (protocol D) is the lm-evaluation-harness default and falls in the \"cut off\" group; 1,024 (F1) is just above the ~1,000 line and still cut off 4.6% to 7.3% of the main study's Qwen3 outputs and up to 23.4% of MiniCPM4.1's (table in section 3).\n",
         "## 1. Table\n",
         "Risk column: **Yes** = limit under about 1,000 tokens (or a context too small to hold a long thought); the others are explained in the notes. Version pins are in section 4. Rows without a risk value are supporting lines.\n",
         "| Tool | Version / commit | File:line (link to the exact commit) | Default | Applies to | Thinking model (e.g. Qwen3) at risk of cut-off at this default? |", "|---|---|---|---|---|---|"]
    for r in rows:
        risk = risk_txt.get(r["thinking_risk"], "(supporting line)")
        L.append(f"| {r['tool']} | {r['pin']}; `{r['commit'][:10]}` | {link(r)} | {r['default']} | {r['applies_to']}{(' — ' + r['note']) if r['note'] else ''} | {risk} |")
    L += ["", "## 2. Tool-calling evaluations specifically\n",
          "| Suite | Output limit used by default | Source |", "|---|---|---|"]
    byp = lambda p, s=None: next(r for r in rows if r["path"].endswith(p) and (s is None or r["line"] == s))
    L += [f"| BFCL, local open models | up to 4,096 tokens: `min(4096, context - prompt - 2)` | {link(byp('base_oss_handler.py', 334))} |",
          f"| BFCL, Claude handlers | 64,000 | {link(byp('claude.py'))} |",
          f"| BFCL, Qwen API handler | 16,384 | {link(byp('qwen.py'))} |",
          f"| BFCL, other API handlers | not set by BFCL (provider default); the only handlers in `api_inference/` that name a max-token argument: {', '.join(f'`{x.split('/')[-1]}`' for x in checks['bfcl api handlers setting a max token argument (files)'])} | grep, `{REPOS['bfcl'][3][:10]}` |",
          f"| lm-evaluation-harness | no tool-calling task found (grep of `lm_eval/tasks` for `tool_call`, `function_call`, `tools:`: {len(checks['lm-eval task yaml with tool_call|function_call|tools:'])} matches); only the generic 256 default | grep, `{REPOS['lm-eval'][3][:10]}` |",
          f"| inspect_ai (core) | no tool-calling benchmark in the core package; its `max_tokens` is None or the provider's value (2,048 for HF) | {link(byp('_generate_config.py'))} |",
          f"| inspect_evals BFCL task | sets no limit (grep of `inspect_evals/bfcl`: {len(checks['inspect_evals/bfcl lines mentioning max_tokens|max_new|GenerateConfig'])} matches), so the provider or server default applies | grep, `{REPOS['inspect_evals'][3][:10]}` |",
          f"| OpenCompass T-Eval | the model config's `max_out_len` (`openicl_infer.py:126` overrides the class default of 512; None if the model config has none); no BFCL dataset config (`bfcl` in `opencompass/configs/datasets`: {len(checks['opencompass dataset configs named like bfcl'])} entries) | {link(byp('openicl_infer.py'))} |",
          f"| HELM | no tool-calling scenario found (python files mentioning `bfcl`, `function_call`, `tool_call`: {len(checks['helm python files mentioning bfcl|function_call|tool_call'])}); generic default 100 | {link(byp('request.py'))} |", ""]
    L += ["## 3. Our own data at those limits (from POSTHOC_A_cutoff_rates.csv; stress records, 3 suites)\n",
          "| Thinking model | Cut off at 256 (D) | Cut off at 1,024 (F1) |", "|---|---|---|"]
    for m, d, f in own:
        L.append(f"| {m}{' (main study)' if m == 'qwen3' else ''} | {d} | {f} |")
    L += ["", "So a 256-token default cuts off a large share of these models' outputs, and even 1,024 is not always enough.\n",
          "## 4. Pins\n", "| Tool | Repository | Pin | Commit |", "|---|---|---|---|"]
    for k, (slug, folder, pin, sha) in REPOS.items():
        L.append(f"| {k} | https://github.com/{slug} | {pin} | `{sha}` |")
    L += ["", "- **Versions we used.** llama-cpp-python: 0.3.35 (installed in this project's `.venv`; `requirements.txt` only says `>=0.2.90`; the Kaggle build is 0.3.35 per the plan). Its bundled llama.cpp commit (`vendor/llama.cpp`) is shown above and has the same `n_predict = -1`. "
          "lm-evaluation-harness: **we did not use it** (no `lm_eval` dependency in `requirements.txt`); our handover notes cite 0.4.13, which is the tag audited here. No `uv.lock` or `pyproject.toml` exists in the repository.",
          "", "## 5. Caveats\n",
          "- Source defaults are not what every user gets: users and tasks routinely set the limit (lm-evaluation-harness has 220 task files that do; HELM and OpenCompass set it per scenario or dataset; BFCL computes it). \"Default\" here means the value in force when nothing is set.",
          "- A limit of None or -1 is not unlimited in practice: the context window (`n_ctx`, `max_model_len`, `num_ctx`) still ends generation, and several of those defaults are small (llama-cpp-python 512, Ollama 4k on small GPUs).",
          "- vLLM and transformers can pick up `max_new_tokens` from a model repo's `generation_config.json`; I did not check any particular model's file. Hosted providers' (OpenAI, Anthropic) server-side defaults are not in these repositories; only the OpenAI OpenAPI spec was read, and it documents no default for chat completions.",
          "- The \"at risk\" column uses the stated ~1,000-token line; 1,024 is borderline (see section 3). It says nothing about how long any specific model thinks on any specific task: our data (section 3) are for our 100-task suites.",
          "- Repositories were read at the tags or commits above, which can change; the BFCL repository was read at a commit (no BFCL release tag was found by pattern), and the openai-openapi spec and inspect_evals at the default-branch commit of the day.",
          "- I did not search every task or dataset config of each tool; the lm-evaluation-harness count (220 files with `max_gen_toks`) and the OpenCompass value counts are regex counts over the pinned checkout and may include shared or generated configs.",
          "- BFCL: the local base handler has one query path with an explicit `max_tokens` (`_query_prompting`, the only `completions.create` calls under `local_inference/`); I did not trace whether every local model handler in the repository goes through it.",
          "- Nothing was run: all values are read from source text.\n",
          "## 6. Files created\n",
          "- `scripts/exploratory/posthoc_default_max_tokens_audit.py`",
          "- `analysis/exploratory/POSTHOC_default_max_tokens_audit.md` (this file) and `POSTHOC_default_max_tokens_audit.json` (the verified citations and the absence checks)",
          "- Outside the repository: shallow clones in `C:\\kx\\src\\` (can be deleted)."]
    (OUT / "POSTHOC_default_max_tokens_audit.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("verified", len(rows), "citations; wrote", OUT / "POSTHOC_default_max_tokens_audit.md")
    print(json.dumps(checks, indent=1)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
