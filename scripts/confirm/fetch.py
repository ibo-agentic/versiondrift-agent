"""Download a confirmation-round GGUF from its Hugging Face repo and check its SHA-256 against PLAN (plan_confirm.MODELS). A file
that does not match is deleted; nothing is ever loaded from an unchecked file."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from .plan_confirm import MODELS, REPO_ROOT


class FetchError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def verified(model: str, root: Path = REPO_ROOT) -> bool:
    repo, fname, sha, size, local, _ = MODELS[model]
    p = root / local
    return p.exists() and p.stat().st_size == size and sha256(p) == sha


def fetch(model: str, root: Path = REPO_ROOT, models_dir: Path | None = None, margin_gb: float = 2.0) -> Path:
    repo, fname, sha, size, local, _ = MODELS[model]
    dst = (models_dir / fname) if models_dir else root / local
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size == size and sha256(dst) == sha:
        return dst
    free = shutil.disk_usage(dst.parent).free
    part = dst.with_suffix(dst.suffix + ".part")
    have = part.stat().st_size if part.exists() else 0
    if free < (size - have) + margin_gb * 1e9:
        raise FetchError(f"{model}: not enough disk space ({free / 1e9:.1f} GB free, need {(size - have) / 1e9:.1f} GB + {margin_gb} GB margin)")
    url = f"https://huggingface.co/{repo}/resolve/main/{fname}"
    r = subprocess.run(["curl", "-L", "-f", "-s", "-S", "-A", "generic-client", "-C", "-", "-o", str(part), url])
    if r.returncode != 0:
        raise FetchError(f"{model}: download failed (curl exit {r.returncode}); the partial file is kept for resuming")
    part.replace(dst)
    got = sha256(dst)
    if got != sha or dst.stat().st_size != size:
        dst.unlink()
        raise FetchError(f"{model}: SHA-256 {got[:16]} does not match the plan's {sha[:16]}; download deleted")
    return dst


def remove(model: str, root: Path = REPO_ROOT, models_dir: Path | None = None) -> None:
    repo, fname, sha, size, local, _ = MODELS[model]
    p = (models_dir / fname) if models_dir else root / local
    if p.exists():
        p.unlink()
