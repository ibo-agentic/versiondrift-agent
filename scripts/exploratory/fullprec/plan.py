"""EXPLORATORY / POST HOC. The fixed design of the full-precision check (analysis/exploratory/FULLPREC_PLAN.md). Settings are copied from
the confirmation round's own generated configs (results_confirm/_generated_configs/D__qwen3-4b__bfcl_simple__t01.yaml and the F2 and
qwen2.5-3b equivalents); tests/test_fullprec.py compares them with those files when they are present."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
PLAN_ID = "plan-fullprec-v1"
RESULTS = "results_exploratory/fullprec"
SUITE, DATA = "bfcl_simple", "data/bfcl_tasks.jsonl"
N_TASKS, N_TRIALS, RUN_SEED, SAMPLED_TEMP = 100, 3, 1234, 0.7
CONDITIONS_PER_RUN = ["baseline", "schema_drift", "fault_reporting"]
EXPECTED_RECORDS = N_TASKS * len(CONDITIONS_PER_RUN)          # one trial per unit
MODELS = {"qwen2.5-3b": "Qwen/Qwen2.5-3B-Instruct", "qwen3-4b": "Qwen/Qwen3-4B"}
OLD, NEW = "qwen2.5-3b", "qwen3-4b"
# (condition, model): thinking setting. F2 = thinking off; it exists only for the Qwen3 model (the old model has no thinking mode, so
# its F2 is its D records, as in the main study and the confirmation round).
COMBOS = [("D", OLD, "default"), ("D", NEW, "default"), ("F2", NEW, "off")]
# lane -> [(condition, model, trials)] in run order; a model stays loaded while consecutive entries use it. Balanced by the token counts of the
# stored llama.cpp runs (Qwen3-4B D writes about 7x more tokens than any other cell).
LANES = {"gpu0": [("D", NEW, [0, 1])], "gpu1": [("D", OLD, [0, 1, 2]), ("D", NEW, [2]), ("F2", NEW, [0, 1, 2])]}
THRESHOLD = 0.05
STRESS = ("schema_drift", "fault_reporting")


def trial_temp(t: int) -> float:
    return 0.0 if t == 0 else SAMPLED_TEMP


def units(results: str = RESULTS) -> list[dict]:
    out = []
    for cond, model, thinking in COMBOS:
        for t in range(N_TRIALS):
            uid = f"{cond}/{model}/{SUITE}/t{t:02d}"
            out.append({"id": uid, "condition": cond, "model": model, "hf_id": MODELS[model], "suite": SUITE, "trial": t, "thinking": thinking,
                        "temperature": trial_temp(t), "trial_seed": RUN_SEED + t, "output_dir": f"{results}/{cond}/{model}/{SUITE}/t{t:02d}", "results": results,
                        "expected_records": EXPECTED_RECORDS})
    return out


def build_unit_config(u: dict) -> dict:
    return {
        "experiment": f"fullprec-{u['condition']}-{u['model']}-{u['suite']}-t{u['trial']:02d}",
        "seed": RUN_SEED, "data": DATA, "output_dir": u["output_dir"], "conditions": list(CONDITIONS_PER_RUN),
        "trials": 1, "trial_temperatures": [u["temperature"]], "trial_seeds": [u["trial_seed"]],
        "prompt_format": "shared", "constrained_decoding": "off",
        "model": {"provider": "fullprec_hf", "hf_id": u["hf_id"], "dtype": "float16", "chat_wrapping": "native", "n_ctx": 4096,
                  "temperature": 0.0, "max_tokens": 256, "seed": RUN_SEED, "thinking": u["thinking"]},
        "perturbations": {"schema_drift": {"enabled": ["field_rename", "field_drop", "type_mutation", "unexpected_field", "enum_drift"]},
                          "runtime_faults": {"enabled": []},
                          "fault_reporting": {"enabled": ["timeout", "tool_exception", "empty_result", "partial_result"]}},
        "executor": {"strict_baseline_args": True},
    }
