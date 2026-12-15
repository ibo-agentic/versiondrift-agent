"""EXPLORATORY / POST HOC. Time estimate for the full-precision check from the generated-token counts of the stored llama.cpp runs
(same pair, suite and trials 0-2; results_confirm). Throughput on a T4 is an ASSUMPTION (not measured): batch size 1 fp16 decoding is
memory-bandwidth bound (T4: 320 GB/s; fp16 weights of 3.1B / 4.0B parameters = about 6.2 / 8.0 GB per generated token, i.e. at most
about 52 / 40 tokens per second) and Hugging Face adds overhead, so 40-65% of that ceiling is used as the range.

    python -m scripts.exploratory.fullprec.estimate     (needs llama_cpp vocab files in C:/kx/vocab)"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

from .plan import COMBOS, N_TRIALS, REPO_ROOT, SUITE

BANDWIDTH_GBS = 320.0
PARAMS_B = {"qwen2.5-3b": 3.09, "qwen3-4b": 4.02}
EFFICIENCY = (0.40, 0.65)
LOAD_MIN = {"qwen2.5-3b": 4.0, "qwen3-4b": 5.0}          # download of fp16 weights (6.2 / 8.0 GB) + load, guess
PREFILL_S_PER_REQUEST = 0.15                              # prompt of ~1k tokens, guess


def main():
    sys.path.insert(0, str(REPO_ROOT / "analysis" / "audit"))
    import _dll_preload
    _dll_preload.preload()
    from llama_cpp import Llama
    rows = []
    for cond, model, _th in COMBOS:
        folder = "D" if (cond == "D") else "F2"
        tok = Llama(f"C:/kx/vocab/{model}.gguf", vocab_only=True, verbose=False)
        n = tot = trunc = 0
        for t in range(N_TRIALS):
            f = glob.glob(str(REPO_ROOT / f"results_confirm/{folder}/{model}/{SUITE}/t{t:02d}/*/raw_outputs.jsonl"))[0]
            for line in open(f, encoding="utf-8"):
                r = json.loads(line)
                k = len(tok.tokenize((r["raw_output"] or "").encode(), add_bos=False, special=True)) + (0 if r.get("truncated") else 1)
                tot += min(k, 256)
                n += 1
                trunc += bool(r.get("truncated"))
        ceiling = BANDWIDTH_GBS / (PARAMS_B[model] * 2.0)
        lo, hi = (tot / (ceiling * e) + n * PREFILL_S_PER_REQUEST for e in EFFICIENCY[::-1])
        rows.append({"cond": cond, "model": model, "requests": n, "mean_new_tokens": tot / n, "truncated_share": trunc / n, "total_tokens": tot,
                     "tok_per_s_range": [round(ceiling * e, 1) for e in EFFICIENCY], "hours_best": round(lo / 3600, 2), "hours_worst": round(hi / 3600, 2)})
    print(json.dumps(rows, indent=1))
    Path(__file__).with_name("estimate.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
