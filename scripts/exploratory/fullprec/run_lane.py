"""EXPLORATORY / POST HOC. Run the units of one lane (one GPU) in one process, loading each model once.

    python -m scripts.exploratory.fullprec.run_lane gpu0 [--root DIR] [--only UNIT_ID ...] [--limit-tasks N]

Same unit logic as scripts/confirm/run_unit.py: one trial of one condition x model per unit, written with upgradecanary.runner.run
(unchanged; its create_client is replaced for this process by a client for the Hugging Face weights), a _status.json that says
'completed' only when the record count is exact, an incomplete earlier attempt of a unit is moved to _failed_attempts first, finished
units are never run again."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from .plan import EXPECTED_RECORDS, LANES, PLAN_ID, REPO_ROOT, RESULTS, build_unit_config, units

_BACKENDS: dict = {}


def make_client_factory(backend_factory):
    """create_client replacement: provider 'fullprec_hf' -> FullPrecClient on a cached backend (one load per model per process)."""
    from .client import FullPrecClient

    def create(model_cfg):
        if model_cfg.get("provider") != "fullprec_hf":
            raise ValueError(f"unexpected provider {model_cfg.get('provider')!r}")
        hf_id = model_cfg["hf_id"]
        if hf_id not in _BACKENDS:
            _BACKENDS.clear()                                        # one model on the GPU at a time
            _BACKENDS[hf_id] = backend_factory(hf_id, model_cfg.get("dtype", "float16"))
        return FullPrecClient(model_cfg, _BACKENDS[hf_id])
    return create


def default_backend_factory(hf_id, dtype):
    from .hf_backend import TransformersBackend
    return TransformersBackend(hf_id, dtype)


def _write_json(p: Path, obj: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def is_done(u: dict, root: Path) -> bool:
    try:
        s = json.loads((root / u["output_dir"] / "_status.json").read_text(encoding="utf-8"))
    except Exception:
        return False
    return bool(s.get("completed") and s.get("num_records") == u["expected_records"] and s.get("plan") == PLAN_ID)


def quarantine(u: dict, root: Path):
    d = root / u["output_dir"]
    if d.exists() and any(d.iterdir()) and not is_done(u, root):
        dest = root / u["results"] / "_failed_attempts" / f"{u['id'].replace('/', '__')}__{int(time.time())}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(d), str(dest))
        return dest
    return None


def run_unit(u: dict, root: Path, backend_factory=default_backend_factory, task_limit: int | None = None) -> int:
    if is_done(u, root):
        print(f"[{u['id']}] already complete, skipped", flush=True)
        return 0
    moved = quarantine(u, root)
    if moved:
        print(f"[{u['id']}] RESUME: moved an incomplete earlier attempt to {moved}", flush=True)
    import upgradecanary.runner as runner
    import yaml
    cfg = build_unit_config(u)
    expected = u["expected_records"]
    if task_limit is not None:                                       # smoke tests only; the status then says completed = False
        cfg["task_limit"] = task_limit
        expected = task_limit * len(cfg["conditions"])
    cfg_path = root / u["results"] / "_generated_configs" / f"{u['id'].replace('/', '__')}.yaml"
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(yaml.safe_dump(cfg, sort_keys=False), encoding="utf-8")
    sp = root / u["output_dir"] / "_status.json"
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.perf_counter()
    old = runner.create_client
    runner.create_client = make_client_factory(backend_factory)
    cwd = os.getcwd()
    try:
        os.chdir(root)
        summary = runner.run(str(cfg_path.relative_to(root)) if cfg_path.is_relative_to(root) else str(cfg_path))
    except Exception as exc:  # noqa: BLE001
        _write_json(sp, {"id": u["id"], "plan": PLAN_ID, "completed": False, "error": f"{type(exc).__name__}: {exc}",
                         "traceback": traceback.format_exc(), "started_utc": started})
        print(f"[{u['id']}] FAILED: {exc}", flush=True)
        return 1
    finally:
        runner.create_client = old
        os.chdir(cwd)
    run_id = summary.get("run_id")
    run_dir = root / cfg["output_dir"] / run_id
    n = summary.get("num_records")
    ok = n == expected and task_limit is None
    mp = run_dir / "run_manifest.json"
    if mp.exists():
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["fullprec"] = {"plan": PLAN_ID, "unit": u["id"], "condition": u["condition"], "trial_index": u["trial"], "started_utc": started,
                         "task_limit": task_limit}
        _write_json(mp, m)
    _write_json(sp, {"id": u["id"], "plan": PLAN_ID, "model": u["model"], "condition": u["condition"], "suite": u["suite"], "trial": u["trial"],
                     "completed": bool(ok), "run_id": run_id, "run_dir": str(run_dir.relative_to(root)).replace("\\", "/"),
                     "num_records": n, "expected_records": u["expected_records"], "started_utc": started,
                     "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "elapsed_seconds": round(time.perf_counter() - t0, 1)})
    print(f"[{u['id']}] {'done' if ok else 'not marked complete'}: {n} records (expected {u['expected_records']})", flush=True)
    return 0 if ok or task_limit is not None else 1


def lane_units(lane: str, results: str = RESULTS) -> list[dict]:
    return [u for (c, m, ts) in LANES[lane] for u in units(results) if u["condition"] == c and u["model"] == m and u["trial"] in ts]


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("lane", choices=sorted(LANES))
    ap.add_argument("--root", default=str(REPO_ROOT))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--limit-tasks", type=int, help="smoke test: only the first N tasks (never marked completed)")
    ap.add_argument("--results", default=RESULTS, help="results folder under --root (use a different one for smoke tests)")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    sys.path.insert(0, str(root))
    rc = 0
    for u in lane_units(a.lane, a.results):
        if a.only and u["id"] not in a.only:
            continue
        rc = run_unit(u, root, task_limit=a.limit_tasks) or rc
        if rc:
            break
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
