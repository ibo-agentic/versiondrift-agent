"""EXPLORATORY / POST HOC. Preflight: the Hugging Face tokenizer's chat template must render exactly the text the GGUF template did.

    python -m scripts.exploratory.fullprec.check_templates     (needs transformers; downloads only the tokenizer files)

Renders the 300 stored prompts (100 tasks x baseline / schema_drift / fault_reporting) for each variant (Qwen2.5-3B default, Qwen3-4B
default thinking, Qwen3-4B enable_thinking=False) and compares sha256 with references.json. Exit 1 on any mismatch."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from .plan import MODELS

VARIANTS = {"qwen2.5-3b|default": ("qwen2.5-3b", None), "qwen3-4b|default": ("qwen3-4b", None), "qwen3-4b|off": ("qwen3-4b", False)}


def check(tokenizers: dict | None = None) -> dict:
    ref = json.loads(Path(__file__).with_name("references.json").read_text(encoding="utf-8"))
    if tokenizers is None:
        from transformers import AutoTokenizer
        tokenizers = {m: AutoTokenizer.from_pretrained(h) for m, h in MODELS.items()}
    res = {"checked": 0, "mismatch": 0, "first_mismatch": None}
    for key, (m, think) in VARIANTS.items():
        kw = {} if think is None else {"enable_thinking": think}
        for k, rec in ref["prompts"].items():
            text = tokenizers[m].apply_chat_template([{"role": "user", "content": rec["prompt"]}], tokenize=False, add_generation_prompt=True, **kw)
            res["checked"] += 1
            if hashlib.sha256(text.encode("utf-8")).hexdigest() != rec["rendered_sha256"][key]:
                res["mismatch"] += 1
                res["first_mismatch"] = res["first_mismatch"] or f"{key} {k}"
    return res


def main() -> int:
    r = check()
    print(json.dumps(r))
    return 1 if r["mismatch"] else 0


if __name__ == "__main__":
    sys.exit(main())
