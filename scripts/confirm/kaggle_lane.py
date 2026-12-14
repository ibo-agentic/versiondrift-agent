"""Kaggle lane for the confirmation round: runs a list of units (plan order) on ONE GPU, exporting every finished trial.

Two ways to pick the units (exactly one):

    # (a) the original: all units of one model on one GPU
    python -m scripts.confirm.kaggle_lane --model minicpm4-8b --gpu 0 --models-dir /kaggle/temp/models \
        --export /kaggle/working/export --stop-epoch <unix time>

    # (b) sharded (DEVIATIONS.md 2026-12-14): shard K of N, one lane per GPU (see scripts/confirm/shards.py)
    python -m scripts.confirm.kaggle_lane --shards 8 --shard 3 --gpu 0 --models-dir /kaggle/temp/models \
        --export /kaggle/working/export --stop-epoch <unix time>

- The GGUF is downloaded from the plan's repo and checked against the plan's SHA-256 (scripts.confirm.fetch); never loaded otherwise.
  In shard mode each lane has its own model folder (<models-dir>/gpu<g>), so two lanes never share or delete each other's file.
- Units already complete (restored from an earlier session) are skipped: finished trials are never redone.
- No unit starts after --stop-epoch (the session budget) or after the plan deadline; a unit still running at the hard limit is
  stopped and its trial stays incomplete.
- After each finished unit its trial folder is copied to --export and the lane's checksum list is rewritten: SHA256SUMS_<model>.txt
  in mode (a), SHA256SUMS_shard<K>of<N>_gpu<g>.txt in mode (b) (one file per lane, so lanes never write the same file).
  events_<model or lane>.jsonl records starts, skips, crashes and stops."""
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
from .shards import DEFAULT_SHARDS, lane_units


def sums_for(export: Path, model: str) -> Path:
    return export / f"SHA256SUMS_{model}.txt"


def lane_tag(shards: int, shard: int, gpu) -> str:
    return f"shard{shard}of{shards}_gpu{gpu}"


def _line(export: Path, p: Path) -> str:
    return f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(export).as_posix()}"


def write_sums(export: Path, model: str) -> None:
    lines = []
    base = export / RESULTS
    for p in sorted(base.rglob("*")):
        if p.is_file() and f"/{model}/" in p.as_posix():
            lines.append(_line(export, p))
    sums_for(export, model).write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_lane_sums(export: Path, tag: str, lane: list[dict]) -> None:
    """Checksum list of every exported file of the lane's own units (restored or new), and of nothing else."""
    lines = []
    for u in lane:
        d = export / u["output_dir"]
        if d.exists():
            lines += [_line(export, p) for p in sorted(d.rglob("*")) if p.is_file()]
    sums_for(export, tag).write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")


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
    ap.add_argument("--model", help="mode (a): run all Kaggle units of this model")
    ap.add_argument("--shards", type=int, help=f"mode (b): number of shards (default {DEFAULT_SHARDS} when --shard is given)")
    ap.add_argument("--shard", type=int, help="mode (b): this account's shard number, 1..N")
    ap.add_argument("--gpu", required=True)
    ap.add_argument("--models-dir", required=True)
    ap.add_argument("--export", required=True)
    ap.add_argument("--stop-epoch", type=float, required=True)
    ap.add_argument("--hard-epoch", type=float, default=None)
    a = ap.parse_args(argv)
    if (a.model is None) == (a.shard is None):
        ap.error("give either --model (one model on this GPU) or --shard (shard lane), not both and not neither")
    if a.model is not None and a.shards is not None:
        ap.error("--shards goes with --shard, not with --model")
    export = Path(a.export)
    export.mkdir(parents=True, exist_ok=True)
    models_dir = Path(a.models_dir)
    if a.shard is not None:
        n = a.shards or DEFAULT_SHARDS
        mine = lane_units(n, a.shard, int(a.gpu))
        who = lane_tag(n, a.shard, a.gpu)
        models_dir = models_dir / f"gpu{a.gpu}"
        write = lambda: write_lane_sums(export, who, mine)  # noqa: E731
    else:
        mine = [u for u in units("kaggle") if u["model"] == a.model]
        if not mine:
            raise SystemExit(f"{a.model} has no Kaggle units in the plan")
        who = a.model
        write = lambda: write_sums(export, a.model)  # noqa: E731
    stop = min(a.stop_epoch, DEADLINE_UTC.timestamp())
    hard = min(a.hard_epoch or stop + 3600, DEADLINE_UTC.timestamp())
    todo = [u for u in mine if not is_done(u, root)]
    log(export, who, "start", f"{len(mine) - len(todo)} of {len(mine)} units already complete")
    if not todo:
        return 0
    for model in dict.fromkeys(u["model"] for u in todo):             # models in plan order, each downloaded once per lane
        gguf = fetch.fetch(model, root, models_dir=models_dir)
        log(export, who, "download", f"{model}: {gguf.name}: SHA-256 matches the plan")
        env = {**os.environ, "CUDA_VISIBLE_DEVICES": str(a.gpu)}
        for u in (x for x in todo if x["model"] == model):
            if time.time() >= stop:
                log(export, who, "stop", f"session budget or deadline reached before {u['id']}; resume in the next session")
                return 0
            try:
                rc = subprocess.run([sys.executable, "-m", "scripts.confirm.run_unit", u["id"], "--gguf", str(gguf)], cwd=root, env=env,
                                    timeout=max(60, hard - time.time())).returncode
            except subprocess.TimeoutExpired:
                log(export, who, "stop", f"{u['id']} stopped at the hard time limit; its trial is incomplete")
                return 0
            if rc != 0:
                log(export, who, "crash", f"{u['id']} failed (exit {rc}); lane stopped")
                return 1
            export_unit(u, root, export)
            write()
        fetch.remove(model, root, models_dir=models_dir)
    log(export, who, "finish", "all units of this lane complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
