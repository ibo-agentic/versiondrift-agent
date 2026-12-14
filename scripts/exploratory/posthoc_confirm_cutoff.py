"""POST HOC — not pre-registered. Parts A and B of analysis/exploratory/POSTHOC_confirm_and_anyof11.md.

    python -m scripts.exploratory.posthoc_confirm_cutoff

Read only: results_confirm/, results_v2/ and results_v3/ (through the main study's own loaders), results_exploratory/granite_thinking/.
Writes into analysis/exploratory/ only: POSTHOC_A_cutoff_rates.csv, POSTHOC_B_pair_numbers.json.

A. For every model x condition x suite of the confirmation round (and the main study's qwen25 / qwen3 and the granite32 thinking-ON arm):
   share of stress records whose output hit the token limit (the runner's `truncated` flag), median / 90th percentile output tokens,
   and among the failing stress records (record_score < 1) how many were cut off.
   Stress records = the two stress conditions of configs/analysis_phase2.yaml (schema_drift, fault_reporting), as in analyze_confirm.py.
   Tokens: the raw output re-tokenized with the model's own GGUF vocabulary (header of the plan's file, fetched with an HTTP range request
   and padded to full size so llama.cpp opens it vocab-only). Main-study qwen25/qwen3 use the local Qwen3-8B vocabulary (same Qwen family
   tokenizer: an assumption); granite32 thinking-ON uses the local granite-3.2-8b vocabulary.
B. The numbers behind Prediction 1 for the four thinking pairs (diff, label, margin to the +-0.05 gate, mean old / new stress score).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from ._common import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "analysis" / "audit"))
OUT = REPO_ROOT / "analysis" / "exploratory"
VOCAB_DIR = Path("C:/kx/vocab")
GRANITE_ARM = REPO_ROOT / "results_exploratory" / "granite_thinking" / "think256"
HEAD = "POST HOC — not pre-registered"


def tokenizer(path):
    import _dll_preload
    _dll_preload.preload()
    from llama_cpp import Llama
    return Llama(str(path), vocab_only=True, verbose=False)


def scan(run_dirs, stress, tok, trial_filter=None):
    """Stress records of the given run folders -> dict of arrays (truncated, tokens, score, think_open, think_closed)."""
    from vdanalysis.loader import record_score
    trunc, toks, fail, think_o, think_c, retry = [], [], [], [], [], 0
    for d in run_dirs:
        d = Path(d)
        with open(d / "parsed_results.jsonl", encoding="utf-8") as fp, open(d / "raw_outputs.jsonl", encoding="utf-8") as fr:
            for lp, lr in zip(fp, fr):
                p, r = json.loads(lp), json.loads(lr)
                if p["condition"] not in stress:
                    continue
                assert (p["task_id"], p["condition"], p["trial_index"]) == (r["task_id"], r["condition"], r["trial_index"])
                out = r.get("raw_output") or ""
                trunc.append(bool(r.get("truncated")))
                retry += bool(r.get("retry_raw_output"))
                toks.append(len(tok.tokenize(out.encode("utf-8"), add_bos=False, special=True)))
                fail.append(record_score(p) < 1.0)
                think_o.append("<think>" in out)
                think_c.append("</think>" in out)
    return {"trunc": np.array(trunc), "tokens": np.array(toks), "fail": np.array(fail),
            "think_open": np.array(think_o), "think_closed": np.array(think_c), "retries": retry}


def row(label, model, cond, suite, thinking, s, extra=None):
    n = len(s["trunc"])
    nf = int(s["fail"].sum())
    nfc = int((s["fail"] & s["trunc"]).sum())
    r = {"model": model, "thinking_model": thinking, "condition": cond, "suite": suite, "source": label, "records": n,
         "cut_off": int(s["trunc"].sum()), "cut_off_rate": float(s["trunc"].mean()),
         "median_tokens": float(np.median(s["tokens"])), "p90_tokens": float(np.percentile(s["tokens"], 90)),
         "max_tokens": int(s["tokens"].max()), "failing": nf, "failing_cut_off": nfc,
         "failing_cut_off_share": (nfc / nf if nf else None), "mean_score": float(1 - s["fail"].mean()),
         "think_open_share": float(s["think_open"].mean()), "think_closed_share": float(s["think_closed"].mean()),
         "retry_records": s["retries"]}
    if extra:
        r.update(extra)
    return r


def main() -> int:
    import csv
    from scripts.confirm.analyze_confirm import ConfirmSource, MainStudySource, gate_cfg
    from scripts.confirm.plan_confirm import MODELS, PAIRS, SUITES, THINKING_PAIRS, conditions_for
    cfg = gate_cfg()
    stress = set(cfg.stress)
    conf = ConfirmSource()
    rows = []
    models = []
    for _, old, new, _, _ in PAIRS:
        for m in (old, new):
            if m not in models:
                models.append(m)
    for m in models:
        tok = tokenizer(VOCAB_DIR / f"{m}.gguf")
        thinking = MODELS[m][5]
        for cond in conditions_for(m):
            for suite in SUITES:
                dirs = conf.run_dirs(cond, m, suite)
                assert len(dirs) == 10, (cond, m, suite, len(dirs))
                rows.append(row("confirmation round", m, cond, suite, thinking, scan(dirs, stress, tok)))
        print("done", m, flush=True)
    # main study qwen25 / qwen3 (same stress conditions, same loaders as analyze_confirm.py --validate-main-study)
    ms = MainStudySource()
    qtok = tokenizer(REPO_ROOT / "models" / "qwen" / "Qwen3-8B-Q4_K_M.gguf")
    for m, th in (("qwen25", False), ("qwen3", True)):
        for cond in ("D", "F1", "F2", "D_RERUN"):
            if cond == "F2" and m == "qwen25":
                continue                                    # qwen25 has no F2 (its F2 = its D records)
            for suite in SUITES:
                dirs = ms.run_dirs(cond, m, suite)
                if not dirs:
                    continue
                rows.append(row("main study (Qwen3-8B vocab)", m, cond, suite, th, scan(dirs, stress, qtok)))
        print("done main", m, flush=True)
    # granite32: main study D (thinking off) and the exploratory thinking-ON arm (think256: 3 trials, 256 tokens)
    gtok = tokenizer(REPO_ROOT / "models" / "granite" / "ibm-granite_granite-3.2-8b-instruct-Q4_K_M.gguf")
    for suite in SUITES:
        dirs = ms.run_dirs("D", "granite32", suite)
        rows.append(row("main study (granite-3.2-8b vocab)", "granite32 (thinking off)", "D", suite, False, scan(dirs, stress, gtok)))
        gd = [d for d in (GRANITE_ARM / suite).iterdir() if d.is_dir() and (d / "parsed_results.jsonl").exists()]
        assert len(gd) == 1
        rows.append(row("exploratory granite thinking arm, 3 trials (granite-3.2-8b vocab)", "granite32 (thinking ON)", "think256", suite, True,
                        scan(gd, stress, gtok)))
    print("done granite", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "POSTHOC_A_cutoff_rates.csv", "w", encoding="utf-8", newline="") as fh:
        fh.write(f"# {HEAD}\n")
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    # ---------------------------------------------------------------- B: the rule's numbers for the four thinking pairs
    from vdanalysis.stats import compare
    B = {}
    for name, old, new, _, _ in THINKING_PAIRS:
        B[name] = {}
        for suite in SUITES:
            B[name][suite] = {}
            for cond in ("D", "F1", "F2"):
                ro = conf.run("D" if cond == "F2" else cond, old, suite)
                rn = conf.run(cond, new, suite)
                c = compare(ro, rn, cfg.stress, cfg.threshold, cfg.reps, cfg.seed, with_ci=True)
                B[name][suite][cond] = {"diff": c.diff, "label": c.label_point, "label_ci": c.label_ci, "ci_lo": c.ci_lo, "ci_hi": c.ci_hi,
                                        "mean_old": c.mean_old, "mean_new": c.mean_new, "n_records": c.n_records, "n_tasks": c.n_tasks,
                                        "neg": c.neg, "pos": c.pos, "fmt_diff": c.fmt_diff, "sem_diff": c.sem_diff}
        print("done B", name, flush=True)
    (OUT / "POSTHOC_B_pair_numbers.json").write_text(json.dumps({"_title": HEAD, "threshold": cfg.threshold, "stress": list(cfg.stress), "pairs": B}, indent=1),
                                                    encoding="utf-8")
    print("wrote", OUT / "POSTHOC_A_cutoff_rates.csv", OUT / "POSTHOC_B_pair_numbers.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
