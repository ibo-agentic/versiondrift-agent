"""Single source of truth for the confirmation round (PLAN_CONFIRM.md, tag plan-confirm-v1).

Models (repo, file, SHA-256: from analysis/exploratory/FEASIBILITY_load_tests.json), pairs, conditions, trials and seeds, machines,
run order, disk plan, deadline, and the per-trial run configs. Configs are built with the main study's own, unchanged
scripts.real_run_one.build_config (protocols D, F1, F2) and scripts.phase2.build.apply_trials (trial keys only)."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PLAN_ID = "plan-confirm-v1"
RESULTS = "results_confirm"
PLAN_DEADLINE_UTC = datetime(2026, 12, 10, 23, 59, tzinfo=timezone(timedelta(hours=5, minutes=30))).astimezone(timezone.utc)
PLAN_DEADLINE_LABEL = "2026-12-10 23:59 IST"
DEADLINE_OVERRIDE = REPO_ROOT / "configs" / "confirm" / "deadline_override.json"


def effective_deadline(path: Path = DEADLINE_OVERRIDE) -> tuple[datetime, str]:
    """The stop date in force: the plan's, unless the logged override file moves it later (DEVIATIONS.md, 2026-12-09). Never earlier."""
    if not path.exists():
        return PLAN_DEADLINE_UTC, PLAN_DEADLINE_LABEL
    o = json.loads(path.read_text(encoding="utf-8"))
    d = datetime.fromisoformat(o["deadline_utc"])
    if d.tzinfo is None or d <= PLAN_DEADLINE_UTC:
        raise ValueError(f"{path}: the override must be a timezone-aware date later than the plan's deadline")
    return d.astimezone(timezone.utc), o["deadline_local"]


DEADLINE_UTC, DEADLINE_LABEL = effective_deadline()

# tag: (HF repo, file, SHA-256, bytes, local path, thinking by default?)
MODELS = {
    "qwen2.5-3b": ("Qwen/Qwen2.5-3B-Instruct-GGUF", "qwen2.5-3b-instruct-q4_k_m.gguf",
                   "626b4a6678b86442240e33df819e00132d3ba7dddfe1cdc4fbb18e0a9615c62d", 2104932768, "models/qwen/qwen2.5-3b-instruct-q4_k_m.gguf", False),
    "qwen3-4b": ("Qwen/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf",
                 "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5", 2497280256, "models/qwen/Qwen3-4B-Q4_K_M.gguf", True),
    "qwen2.5-1.5b": ("Qwen/Qwen2.5-1.5B-Instruct-GGUF", "qwen2.5-1.5b-instruct-q4_k_m.gguf",
                     "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e", 1117320736, "models/qwen/qwen2.5-1.5b-instruct-q4_k_m.gguf", False),
    "qwen3-1.7b": ("unsloth/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf",
                   "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897", 1107409472, "models/qwen/Qwen3-1.7B-Q4_K_M.gguf", True),
    "smollm2-1.7b": ("bartowski/SmolLM2-1.7B-Instruct-GGUF", "SmolLM2-1.7B-Instruct-Q4_K_M.gguf",
                     "77665ea4815999596525c636fbeb56ba8b080b46ae85efef4f0d986a139834d7", 1055609824, "models/smollm/SmolLM2-1.7B-Instruct-Q4_K_M.gguf", False),
    "smollm3-3b": ("ggml-org/SmolLM3-3B-GGUF", "SmolLM3-Q4_K_M.gguf",
                   "8334b850b7bd46238c16b0c550df2138f0889bf433809008cc17a8b05761863e", 1915305312, "models/smollm/SmolLM3-Q4_K_M.gguf", True),
    "minicpm4-8b": ("openbmb/MiniCPM4-8B-GGUF", "MiniCPM4-8B-Q4_K_M.gguf",
                    "80b99ec4ceac302e7d474c8659e96b9f6c3bbeb73c41b2ef841c7fcb6d8250f3", 4965526048, "models/minicpm/MiniCPM4-8B-Q4_K_M.gguf", False),
    "minicpm4.1-8b": ("openbmb/MiniCPM4.1-8B-GGUF", "MiniCPM4.1-8B-Q4_K_M.gguf",
                      "9d2ffb9145bf7a88ddb94b2542b42d925293666c42962aa158eeb62fc9708654", 4965526048, "models/minicpm/MiniCPM4.1-8B-Q4_K_M.gguf", True),
    "qwen2-1.5b": ("Qwen/Qwen2-1.5B-Instruct-GGUF", "qwen2-1_5b-instruct-q4_k_m.gguf",
                   "f521a15453fd7f820e8467f4a307c99e44f5ab9cc24273d2fe67cd7cb1288f05", 986045824, "models/qwen/qwen2-1_5b-instruct-q4_k_m.gguf", False),
    "granite-3.1-2b": ("bartowski/granite-3.1-2b-instruct-GGUF", "granite-3.1-2b-instruct-Q4_K_M.gguf",
                       "774269c82fde2720ea18dcf457fb5bd028fe096139a0735f4ad59c0a270cfc9c", 1545295424, "models/granite/granite-3.1-2b-instruct-Q4_K_M.gguf", False),
    "granite-3.2-2b": ("bartowski/ibm-granite_granite-3.2-2b-instruct-GGUF", "ibm-granite_granite-3.2-2b-instruct-Q4_K_M.gguf",
                       "e1b915b0849becf4fdda188dee7b09cbebbfabd71c6f3f2b75dd3eca0a8fded1", 1545296512, "models/granite/ibm-granite_granite-3.2-2b-instruct-Q4_K_M.gguf", False),
    "granite-3.3-2b": ("ibm-granite/granite-3.3-2b-instruct-GGUF", "granite-3.3-2b-instruct-Q4_K_M.gguf",
                       "ac71e9e32c0bea919b409c5918f69ca74339854b0319c5065e4e9fb6d95c4852", 1545303328, "models/granite/granite-3.3-2b-instruct-Q4_K_M.gguf", False),
    "falcon3-3b": ("tiiuae/Falcon3-3B-Instruct-GGUF", "Falcon3-3B-Instruct-q4_k_m.gguf",
                   "ac9bc2edb58a961f77db11ae89e7f23b610d8b15c2ef603d1e7cb390c50d1aad", 2005684448, "models/falcon/Falcon3-3B-Instruct-q4_k_m.gguf", False),
    "falcon-h1-3b": ("tiiuae/Falcon-H1-3B-Instruct-GGUF", "Falcon-H1-3B-Instruct-Q4_K_M.gguf",
                     "1926265eab19b0e47f0c2739e499a18e388373a616d71a218b924d5b95bdf702", 1888612384, "models/falcon/Falcon-H1-3B-Instruct-Q4_K_M.gguf", False),
    "olmo-2-7b": ("allenai/OLMo-2-1124-7B-Instruct-GGUF", "olmo-2-1124-7B-instruct-Q4_K_M.gguf",
                  "e08112e5f84aab7c05fa6e713c58e5214cd5d8e32ed773ff3354b006eed41b95", 4472020256, "models/olmo/olmo-2-1124-7B-instruct-Q4_K_M.gguf", False),
    "olmo-3-7b": ("bartowski/allenai_Olmo-3-7B-Instruct-GGUF", "allenai_Olmo-3-7B-Instruct-Q4_K_M.gguf",
                  "f20a42d5d72d467c11aebd2de940389c4ad9511febf14957dbcfd3789bedf3bf", 4471601792, "models/olmo/allenai_Olmo-3-7B-Instruct-Q4_K_M.gguf", False),
}

# (name, old, new, kind, machine); laptop pairs are listed in the fixed laptop order
PAIRS = [
    ("minicpm4-8b->minicpm4.1-8b", "minicpm4-8b", "minicpm4.1-8b", "thinking", "kaggle"),
    ("qwen2.5-3b->qwen3-4b", "qwen2.5-3b", "qwen3-4b", "thinking", "laptop"),
    ("smollm2-1.7b->smollm3-3b", "smollm2-1.7b", "smollm3-3b", "thinking", "laptop"),
    ("qwen2-1.5b->qwen2.5-1.5b", "qwen2-1.5b", "qwen2.5-1.5b", "non-thinking", "laptop"),
    ("qwen2.5-1.5b->qwen3-1.7b", "qwen2.5-1.5b", "qwen3-1.7b", "thinking", "laptop"),
    ("olmo-2-7b->olmo-3-7b", "olmo-2-7b", "olmo-3-7b", "non-thinking", "laptop"),
    ("granite-3.1-2b->granite-3.2-2b", "granite-3.1-2b", "granite-3.2-2b", "non-thinking", "laptop"),
    ("granite-3.2-2b->granite-3.3-2b", "granite-3.2-2b", "granite-3.3-2b", "non-thinking", "laptop"),
    ("falcon3-3b->falcon-h1-3b", "falcon3-3b", "falcon-h1-3b", "non-thinking", "laptop"),
]
THINKING_PAIRS = [p for p in PAIRS if p[3] == "thinking"]
NONTHINKING_PAIRS = [p for p in PAIRS if p[3] == "non-thinking"]

SUITES = {"synthetic": "data/base_tasks.jsonl", "bfcl_simple": "data/bfcl_tasks.jsonl", "bfcl_multiple": "data/bfcl_multiple_tasks.jsonl"}
N_TASKS = 100
CONDITIONS_PER_RUN = 3                 # the main study's configs: baseline, schema_drift, fault_reporting (verdicts use the two stress ones)
N_TRIALS = 10
RUN_SEED = 1234
# condition: (build_config protocol, trial seed base) -- D_RERUN = the main study's D_AA2 design (same prompts, other trial seeds)
CONDITIONS = {"D": ("D", 1234), "F1": ("F1", 1234), "F2": ("F2", 1234), "D_RERUN": ("D", 5678)}


def trial_temps() -> list[float]:
    return [0.0] + [0.7] * (N_TRIALS - 1)


def conditions_for(model: str) -> list[str]:
    """F2 (thinking off) only for models that think by default; an older model's F2 records are its D records (as in the main
    study, where F2 exists only for qwen3)."""
    return ["D", "F1", "F2", "D_RERUN"] if MODELS[model][5] else ["D", "F1", "D_RERUN"]


def pair_by_name(name: str):
    return next(p for p in PAIRS if p[0] == name)


QUEUE_OVERRIDE = REPO_ROOT / "configs" / "confirm" / "queue_override.json"


def machine_models(machine: str, planned: bool = False) -> list[str]:
    """Models of the machine in first-use order (laptop order fixed in the plan); a model shared by two pairs appears once.
    The laptop order in force is the logged override (DEVIATIONS.md, 2026-12-09) if the file exists; `planned=True` gives the
    tagged plan's own order (used for the tagged run_config.json)."""
    out = []
    for _, old, new, _, m in PAIRS:
        if m == machine:
            for x in (old, new):
                if x not in out:
                    out.append(x)
    if machine == "laptop" and not planned and QUEUE_OVERRIDE.exists():
        order = json.loads(QUEUE_OVERRIDE.read_text(encoding="utf-8"))["model_order"]
        if sorted(order) != sorted(out):
            raise ValueError(f"{QUEUE_OVERRIDE}: model_order must contain exactly the laptop models, each once")
        return order
    return out


def units(machine: str, planned: bool = False) -> list[dict]:
    """Ordered run units (one trial of one condition x model x suite each). Order: pairs in plan order; within a model all
    conditions, suites and trials; a shared model's units run with the first pair that uses it."""
    out = []
    for model in machine_models(machine, planned):
        for cond in conditions_for(model):
            for suite in SUITES:
                for t in range(N_TRIALS):
                    out.append(unit(model, cond, suite, t, machine))
    return out


def unit(model: str, cond: str, suite: str, t: int, machine: str) -> dict:
    proto, seed_base = CONDITIONS[cond]
    return {"id": f"{cond}/{model}/{suite}/t{t:02d}", "model": model, "condition": cond, "config_protocol": proto, "suite": suite,
            "trial": t, "trial_seed": seed_base + t, "temperature": trial_temps()[t], "run_seed": RUN_SEED, "machine": machine,
            "data": SUITES[suite], "gguf": MODELS[model][4],
            "output_dir": f"{RESULTS}/{cond}/{model}/{suite}/t{t:02d}",
            "expected_records": N_TASKS * CONDITIONS_PER_RUN}


def build_unit_config(u: dict, gguf: str | None = None) -> dict:
    """The main study's build_config for the unit's protocol, with only experiment, output_dir and the trial keys changed."""
    import sys
    sys.path.insert(0, str(REPO_ROOT))
    from scripts.phase2.build import apply_trials
    from scripts.real_run_one import build_config
    cfg = build_config(u["model"], gguf or u["gguf"], u["suite"], u["data"], protocol=u["config_protocol"], output_dir=u["output_dir"])
    if cfg["seed"] != RUN_SEED or cfg["model"]["seed"] != RUN_SEED:
        raise ValueError(f"{u['id']}: run seed {cfg['seed']} is not {RUN_SEED}")
    sampled = cfg["trial_temperatures"][1]
    if u["temperature"] not in (0.0, sampled):
        raise ValueError(f"{u['id']}: temperature {u['temperature']} is neither greedy nor the protocol's sampled {sampled}")
    cfg = copy.deepcopy(cfg)
    apply_trials(cfg, [u["trial_seed"]], [u["temperature"]])
    cfg["experiment"] = f"confirm-{u['condition']}-{u['model']}-{u['suite']}-t{u['trial']:02d}"
    return cfg


def disk_plan(machine: str, planned: bool = False) -> list[tuple[str, str]]:
    """[('download'|'delete', model)] in run order: a model is downloaded (SHA-256 checked) before its first unit and deleted
    after its last unit on this machine, so a model shared by two pairs is downloaded once."""
    order = units(machine, planned)
    last = {u["model"]: i for i, u in enumerate(order)}
    plan, seen = [], set()
    for i, u in enumerate(order):
        if u["model"] not in seen:
            plan.append(("download", u["model"]))
            seen.add(u["model"])
        if last[u["model"]] == i:
            plan.append(("delete", u["model"]))
    return plan


# minutes per trial and suite (100 tasks, 3 conditions), from results_v3/phase2_laptop_progress.log by size class; thinking
# models scaled from qwen3-8B (PLANNING_confirm_round.md). Used only for queue estimates.
_CLASS = {"small": {"D": 1.5, "F1": 1.6, "D_RERUN": 1.9}, "mid": {"D": 2.3, "F1": 2.4, "D_RERUN": 2.7},
          "large": {"D": 3.6, "F1": 4.1, "D_RERUN": 4.1}}
_Q3 = {"D": 25.1, "F1": 38.1, "D_RERUN": 27.1, "F2": 3.6}
_SIZE = {"qwen2-1.5b": "small", "qwen2.5-1.5b": "small", "smollm2-1.7b": "small", "granite-3.1-2b": "small", "granite-3.2-2b": "small",
         "granite-3.3-2b": "small", "qwen2.5-3b": "mid", "falcon3-3b": "mid", "falcon-h1-3b": "mid", "olmo-2-7b": "large",
         "olmo-3-7b": "large", "minicpm4-8b": "large"}
_THINK_SCALE = {"qwen3-1.7b": 0.45, "smollm3-3b": 0.55, "qwen3-4b": 0.6, "minicpm4.1-8b": 1.0}


def estimated_minutes(u: dict) -> float:
    if u["model"] in _THINK_SCALE:
        return _Q3[u["condition"]] * _THINK_SCALE[u["model"]]
    return _CLASS[_SIZE[u["model"]]][u["condition"]]


def run_config_doc() -> dict:
    """The round's run config (written to configs/confirm/run_config.json)."""
    return {"plan": PLAN_ID, "results_folder": RESULTS, "deadline_utc": PLAN_DEADLINE_UTC.isoformat(), "deadline_local": PLAN_DEADLINE_LABEL,
            "run_seed": RUN_SEED, "n_trials": N_TRIALS, "trial_temperatures": trial_temps(),
            "conditions": {c: {"build_config_protocol": p, "trial_seeds": [b + t for t in range(N_TRIALS)]} for c, (p, b) in CONDITIONS.items()},
            "suites": SUITES, "tasks_per_suite": N_TASKS, "conditions_per_run": ["baseline", "schema_drift", "fault_reporting"],
            "models": {k: {"repo": v[0], "file": v[1], "sha256": v[2], "bytes": v[3], "local_path": v[4], "thinking_by_default": v[5],
                           "conditions": conditions_for(k)} for k, v in MODELS.items()},
            "pairs": [{"name": n, "old": o, "new": w, "kind": k, "machine": m} for n, o, w, k, m in PAIRS],
            "machines": {m: {"model_order": machine_models(m, True), "units": len(units(m, True)),
                             "estimated_hours": round(sum(estimated_minutes(u) for u in units(m, True)) / 60, 1),
                             "disk_plan": disk_plan(m, True)} for m in ("laptop", "kaggle")}}
