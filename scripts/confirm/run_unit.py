"""Run ONE confirmation-round unit (one trial of one condition x model x suite) in its own process.

    python -m scripts.confirm.run_unit D/qwen3-4b/synthetic/t03 [--gguf PATH]

Writes results_confirm/<cond>/<model>/<suite>/tNN/<run_id>/... and tNN/_status.json (completed only when the record count is
exactly 100 tasks x 3 conditions). An earlier incomplete attempt of the SAME trial is moved to results_confirm/_failed_attempts/
first; finished trials are never run again. Exit 0 = done (or already done), 1 = failed."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

from .plan_confirm import PLAN_ID, REPO_ROOT, RESULTS, build_unit_config, units

sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "analysis" / "audit"))


def find_unit(uid: str) -> dict:
    for m in ("laptop", "kaggle"):
        for u in units(m):
            if u["id"] == uid:
                return u
    raise KeyError(uid)


def status_path(u: dict, root: Path = REPO_ROOT) -> Path:
    return root / u["output_dir"] / "_status.json"


def is_done(u: dict, root: Path = REPO_ROOT) -> bool:
    try:
        s = json.loads(status_path(u, root).read_text(encoding="utf-8"))
    except Exception:
        return False
    return bool(s.get("completed") and s.get("num_records") == u["expected_records"] and s.get("plan") == PLAN_ID)


def quarantine(u: dict, root: Path = REPO_ROOT) -> Path | None:
    d = root / u["output_dir"]
    if d.exists() and any(d.iterdir()) and not is_done(u, root):
        dest = root / RESULTS / "_failed_attempts" / f"{u['id'].replace('/', '__')}__{int(time.time())}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(d), str(dest))
        return dest
    return None


def write_json(p: Path, obj: dict) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=2, sort_keys=True), encoding="utf-8")


def run_unit(u: dict, gguf: str | None = None, root: Path = REPO_ROOT) -> int:
    if is_done(u, root):
        print(f"[{u['id']}] already complete, skipped", flush=True)
        return 0
    moved = quarantine(u, root)
    if moved:
        print(f"[{u['id']}] RESUME: moved an incomplete earlier attempt to {moved}", flush=True)
    os.chdir(root)
    import _dll_preload
    _dll_preload.preload()
    from scripts.phase2.build import write_config
    cfg = build_unit_config(u, gguf)
    cfg_path = write_config(cfg, root / RESULTS / "_generated_configs" / f"{u['id'].replace('/', '__')}.yaml")
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    t0 = time.perf_counter()
    sp = status_path(u, root)
    try:
        from upgradecanary.runner import run
        summary = run(str(cfg_path))
    except Exception as exc:  # noqa: BLE001
        write_json(sp, {"id": u["id"], "plan": PLAN_ID, "completed": False, "error": f"{type(exc).__name__}: {exc}",
                        "traceback": traceback.format_exc(), "started_utc": started})
        print(f"[{u['id']}] FAILED: {exc}", flush=True)
        return 1
    run_id = summary.get("run_id")
    run_dir = root / cfg["output_dir"] / run_id if run_id else None
    n = summary.get("num_records")
    ok = n == u["expected_records"]
    if run_dir and (run_dir / "run_manifest.json").exists():
        mp = run_dir / "run_manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["confirm"] = {"plan": PLAN_ID, "unit": u["id"], "condition": u["condition"], "trial_index": u["trial"],
                        "machine": u["machine"], "started_utc": started}
        write_json(mp, m)
    write_json(sp, {"id": u["id"], "plan": PLAN_ID, "model": u["model"], "condition": u["condition"], "suite": u["suite"],
                    "trial": u["trial"], "completed": bool(ok), "run_id": run_id,
                    "run_dir": str(run_dir.relative_to(root)).replace("\\", "/") if run_dir else None,
                    "num_records": n, "expected_records": u["expected_records"], "started_utc": started,
                    "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    "elapsed_seconds": round(time.perf_counter() - t0, 1)})
    print(f"[{u['id']}] {'done' if ok else 'RECORD COUNT MISMATCH'}: {n} records (expected {u['expected_records']})", flush=True)
    return 0 if ok else 1


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("unit")
    ap.add_argument("--gguf")
    a = ap.parse_args(argv)
    return run_unit(find_unit(a.unit), a.gguf)


if __name__ == "__main__":
    raise SystemExit(main())
