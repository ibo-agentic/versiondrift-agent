"""Kaggle lane for the confirmation round: runs ONE model's units (plan order) on ONE GPU, exporting every finished trial.

    python -m scripts.confirm.kaggle_lane --model minicpm4-8b --gpu 0 --models-dir /kaggle/temp/models \
        --export /kaggle/working/export --stop-epoch <unix time>

- The GGUF is downloaded from the plan's repo and checked against the plan's SHA-256 (scripts.confirm.fetch); never loaded otherwise.
- Units already complete (restored from an earlier session) are skipped: finished trials are never redone.
- No unit starts after --stop-epoch (the session budget) or after the plan deadline; a unit still running at the hard limit is
  stopped and its trial stays incomplete.
- After each finished unit its trial folder is copied to --export and SHA256SUMS_<model>.txt is rewritten (one file per lane,
  so two lanes never write the same file). events_<model>.jsonl records starts, skips, crashes and stops."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import fetch
from .plan_confirm import DEADLINE_UTC, REPO_ROOT, RESULTS, units
from .run_unit import is_done


def sums_for(export: Path, model: str) -> Path:
    return export / f"SHA256SUMS_{model}.txt"


def write_sums(export: Path, model: str) -> None:
    lines = []
    base = export / RESULTS
    for p in sorted(base.rglob("*")):
        if p.is_file() and f"/{model}/" in p.as_posix():
            lines.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(export).as_posix()}")
    sums_for(export, model).write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_unit(u: dict, root: Path, export: Path) -> None:
    src = root / u["output_dir"]
    dst = export / u["output_dir"]
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)


def log(export: Path, model: str, kind: str, msg: str) -> None:
    rec = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "model": model, "kind": kind, "msg": msg}
    with open(export / f"events_{model}.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(f"[{model}] {kind}: {msg}", flush=True)


def main(argv=None, root: Path = REPO_ROOT) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True)
    ap.add_argument("--gpu", required=True)
    ap.add_argument("--models-dir", required=True)
    ap.add_argument("--export", required=True)
    ap.add_argument("--stop-epoch", type=float, required=True)
    ap.add_argument("--hard-epoch", type=float, default=None)
    a = ap.parse_args(argv)
    export = Path(a.export)
    export.mkdir(parents=True, exist_ok=True)
    mine = [u for u in units("kaggle") if u["model"] == a.model]
    if not mine:
        raise SystemExit(f"{a.model} has no Kaggle units in the plan")
    stop = min(a.stop_epoch, DEADLINE_UTC.timestamp())
    hard = min(a.hard_epoch or stop + 3600, DEADLINE_UTC.timestamp())
    todo = [u for u in mine if not is_done(u, root)]
    log(export, a.model, "start", f"{len(mine) - len(todo)} of {len(mine)} units already complete")
    if not todo:
        return 0
    gguf = fetch.fetch(a.model, root, models_dir=Path(a.models_dir))
    log(export, a.model, "download", f"{gguf.name}: SHA-256 matches the plan")
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(a.gpu)}
    for u in todo:
        if time.time() >= stop:
            log(export, a.model, "stop", f"session budget or deadline reached before {u['id']}; resume in the next session")
            return 0
        try:
            rc = subprocess.run([sys.executable, "-m", "scripts.confirm.run_unit", u["id"], "--gguf", str(gguf)], cwd=root, env=env,
                                timeout=max(60, hard - time.time())).returncode
        except subprocess.TimeoutExpired:
            log(export, a.model, "stop", f"{u['id']} stopped at the hard time limit; its trial is incomplete")
            return 0
        if rc != 0:
            log(export, a.model, "crash", f"{u['id']} failed (exit {rc}); lane stopped")
            return 1
        export_unit(u, root, export)
        write_sums(export, a.model)
    fetch.remove(a.model, root, models_dir=Path(a.models_dir))
    log(export, a.model, "finish", "all units of this model complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
