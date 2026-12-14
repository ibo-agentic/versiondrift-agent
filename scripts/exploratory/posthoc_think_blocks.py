"""POST HOC — not pre-registered. Part B support: how much do the four newer thinking models actually think under D, F1 and F2?

    python -m scripts.exploratory.posthoc_think_blocks

Read only (results_confirm/). Writes analysis/exploratory/POSTHOC_B_think_blocks.json (also the D and D-rerun verdicts of the four thinking pairs).
For the stress records of each newer thinking model x condition x suite: share of outputs with a non-empty <think>...</think> block,
share with an opened but unclosed <think> block, and the median character length of closed non-empty blocks. Characters, not tokens:
this check needs no tokenizer. The <think> tag is the Qwen3 / SmolLM3 / MiniCPM4.1 convention (checked below: if a model never writes
the tag, its shares are 0 and that is reported as is).
"""
from __future__ import annotations

import json
import re

import numpy as np

from ._common import REPO_ROOT

OUT = REPO_ROOT / "analysis" / "exploratory"
MODELS = ["qwen3-1.7b", "qwen3-4b", "smollm3-3b", "minicpm4.1-8b"]
BLOCK = re.compile(r"<think>(.*?)</think>", re.S)


def main() -> int:
    from scripts.confirm.analyze_confirm import ConfirmSource, gate_cfg
    from scripts.confirm.plan_confirm import SUITES
    stress = set(gate_cfg().stress)
    conf = ConfirmSource()
    res = {"_title": "POST HOC — not pre-registered", "rows": []}
    for m in MODELS:
        for cond in ("D", "F1", "F2"):
            for suite in SUITES:
                n = nonempty = unclosed = empty = 0
                lens = []
                for d in conf.run_dirs(cond, m, suite):
                    with open(d / "raw_outputs.jsonl", encoding="utf-8") as fr:
                        for line in fr:
                            r = json.loads(line)
                            if r["condition"] not in stress:
                                continue
                            out = r.get("raw_output") or ""
                            n += 1
                            mm = BLOCK.search(out)
                            if mm:
                                body = mm.group(1).strip()
                                if body:
                                    nonempty += 1
                                    lens.append(len(body))
                                else:
                                    empty += 1
                            elif "<think>" in out:
                                unclosed += 1
                res["rows"].append({"model": m, "condition": cond, "suite": suite, "records": n, "nonempty_block": nonempty, "empty_block": empty,
                                    "unclosed_block": unclosed, "median_chars_closed_nonempty": float(np.median(lens)) if lens else None})
        print("done", m, flush=True)
    # D rerun (other trial seeds, same prompts) of the four thinking pairs: is the D verdict stable?
    from scripts.confirm.analyze_confirm import verdict
    from scripts.confirm.plan_confirm import THINKING_PAIRS
    cfg = gate_cfg()
    res["d_rerun"] = {name: {s: {c: (lambda v: {"diff": v["diff"], "label": v["label"]})(verdict(conf, cfg, c, old, new, s)) for c in ("D", "D_RERUN")}
                             for s in SUITES} for name, old, new, _, _ in THINKING_PAIRS}
    (OUT / "POSTHOC_B_think_blocks.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
