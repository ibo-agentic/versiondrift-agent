"""EXPLORATORY / POST HOC. Build scripts/exploratory/fullprec/references.json (run once, locally; read only on the stored results).

    python -m scripts.exploratory.fullprec.build_references --vocab C:/kx/vocab

For the 300 prompts of bfcl_simple (100 tasks x baseline / schema_drift / fault_reporting, identical for every model):
  * prompt_sha256: the hash the main-study-style runner stored for the prompt (results_confirm/D/qwen3-4b/bfcl_simple/t00);
  * rendered_sha256[variant]: hash of the text the llama.cpp runs sent to the model, i.e. the GGUF's own chat template rendered by
    llama-cpp-python's Jinja2ChatFormatter as LlamaCppClient does (add_generation_prompt, one user turn, enable_thinking only when set).
The prompt text is kept too (so the check needs no task code). The Kaggle notebook compares the Hugging Face tokenizer's rendering with these hashes before any generation."""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import sys
from pathlib import Path

from .plan import REPO_ROOT

VARIANTS = {"qwen2.5-3b|default": ("qwen2.5-3b", None), "qwen3-4b|default": ("qwen3-4b", None), "qwen3-4b|off": ("qwen3-4b", False)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocab", default="C:/kx/vocab")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(REPO_ROOT / "analysis" / "audit"))
    import _dll_preload
    _dll_preload.preload()
    from llama_cpp.llama_chat_format import Jinja2ChatFormatter
    from scripts.exploratory.posthoc_A3b_template_dates import read_template
    src = glob.glob(str(REPO_ROOT / "results_confirm/D/qwen3-4b/bfcl_simple/t00/*/raw_outputs.jsonl"))[0]
    rows = [json.loads(l) for l in open(src, encoding="utf-8")]
    fm = {}
    for key, (gg, think) in VARIANTS.items():
        t = read_template(Path(a.vocab) / f"{gg}.gguf")
        fm[key] = (Jinja2ChatFormatter(template=t, eos_token="<|im_end|>", bos_token="<|endoftext|>", add_generation_prompt=True), think)
    out = {"source": "results_confirm/D/qwen3-4b/bfcl_simple/t00 (prompts); GGUF chat templates of Qwen2.5-3B-Instruct-GGUF and Qwen3-4B-GGUF (rendering)",
           "prompts": {}, "examples": {}}
    for r in rows:
        k = f"{r['task_id']}|{r['condition']}"
        assert hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest() == r["prompt_sha256"]
        rec = {"prompt": r["prompt"], "prompt_sha256": r["prompt_sha256"], "rendered_sha256": {}}
        for key, (f, think) in fm.items():
            kw = {} if think is None else {"enable_thinking": think}
            text = f(messages=[{"role": "user", "content": r["prompt"]}], **kw).prompt
            rec["rendered_sha256"][key] = hashlib.sha256(text.encode("utf-8")).hexdigest()
            out["examples"].setdefault(key, {"key": k, "rendered": text})
        out["prompts"][k] = rec
    p = Path(__file__).with_name("references.json")
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", p, len(out["prompts"]), "prompts")


if __name__ == "__main__":
    main()
