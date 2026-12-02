"""Download a confirmation-round GGUF from its Hugging Face repo and check its SHA-256 against PLAN (plan_confirm.MODELS). A file
that does not match is deleted; nothing is ever loaded from an unchecked file."""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .plan_confirm import MODELS, REPO_ROOT, machine_models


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


URL = "https://huggingface.co/{repo}/resolve/main/{fname}"
# Operational download policy (DEVIATIONS.md, 2026-12-02): resume + growing waits, give up after 2 h without progress.
WAIT_FIRST_S, WAIT_MAX_S, GIVE_UP_S = 15, 600, 7200
_sleep = time.sleep
_clock = time.monotonic


def url_for(model: str) -> str:
    repo, fname = MODELS[model][:2]
    return URL.format(repo=repo, fname=fname)


def _curl(url: str, part: Path) -> int:
    """One curl attempt that continues the partial file. A stalled connection (under 1 kB/s for 60 s) ends the attempt."""
    return subprocess.run(["curl", "-L", "-f", "-s", "-S", "-A", "generic-client", "-C", "-", "--connect-timeout", "30",
                           "--speed-time", "60", "--speed-limit", "1000", "-o", str(part), url]).returncode


def _check_or_delete(model: str, dst: Path) -> None:
    repo, fname, sha, size, local, _ = MODELS[model]
    got = sha256(dst)
    if got != sha or dst.stat().st_size != size:
        dst.unlink()
        raise FetchError(f"{model}: SHA-256 {got[:16]} does not match the plan's {sha[:16]}; file deleted")


def fetch(model: str, root: Path = REPO_ROOT, models_dir: Path | None = None, margin_gb: float = 2.0, log=None, deadline=None) -> Path:
    """Return a SHA-256-checked file for `model`.
    1. A correct file already in place (the plan's path, or models/<file name> copied in by hand) is used; no download.
    2. A wrong file in place is deleted (never used), then the download runs.
    3. Download: curl resumes the .part file; on failure wait 15 s, 30 s, ... (max 10 min), reset after any progress, and give up
       after 2 h of tries without progress (or at `deadline`). Every retry goes to `log(kind, message)`."""
    log = log or (lambda kind, msg: print(f"{kind}: {msg}", flush=True))
    repo, fname, sha, size, local, _ = MODELS[model]
    dst = (models_dir / fname) if models_dir else root / local
    dst.parent.mkdir(parents=True, exist_ok=True)
    flat = (models_dir or root / "models") / fname           # a file copied into the models folder without the subfolder
    for cand in (dst, flat):
        if cand.exists() and cand.stat().st_size == size and sha256(cand) == sha:
            if cand != dst:
                shutil.move(str(cand), str(dst))
            log("preplaced", f"{model}: correct file found (SHA-256 matches the plan); download skipped")
            return dst
    for cand in (dst, flat):
        if cand.exists():
            log("wrong_file", f"{model}: {cand} does not match the plan (size {cand.stat().st_size}); it is deleted and not used")
            cand.unlink()
    part = dst.with_suffix(dst.suffix + ".part")
    if part.exists() and part.stat().st_size > size:
        part.unlink()
    have = part.stat().st_size if part.exists() else 0
    free = shutil.disk_usage(dst.parent).free
    if free < (size - have) + margin_gb * 1e9:
        raise FetchError(f"{model}: not enough disk space ({free / 1e9:.1f} GB free, need {(size - have) / 1e9:.1f} GB + {margin_gb} GB margin)")
    url = url_for(model)
    wait, stuck_since, attempt = WAIT_FIRST_S, _clock(), 0
    while (part.stat().st_size if part.exists() else 0) < size:
        before = part.stat().st_size if part.exists() else 0
        attempt += 1
        rc = _curl(url, part)
        after = part.stat().st_size if part.exists() else 0
        if rc == 0 and after >= size:
            break
        if after > before:
            wait, stuck_since = WAIT_FIRST_S, _clock()      # progress: the waits start again
        idle = _clock() - stuck_since
        if idle + wait > GIVE_UP_S:
            raise FetchError(f"{model}: download failed (curl exit {rc}) and no progress for {idle / 60:.0f} min; the partial file "
                             f"({after / 1e9:.2f} of {size / 1e9:.2f} GB) is kept; start again, or copy the file in by hand")
        if deadline is not None and datetime.now(timezone.utc) + timedelta(seconds=wait) >= deadline:
            raise FetchError(f"{model}: download not finished at the deadline (curl exit {rc}); partial file kept")
        log("download_retry", f"{model}: attempt {attempt} ended (curl exit {rc}), {after / 1e6:.0f} of {size / 1e6:.0f} MB; "
                              f"waiting {wait} s, then resuming")
        _sleep(wait)
        wait = min(wait * 2, WAIT_MAX_S)
    part.replace(dst)
    _check_or_delete(model, dst)
    return dst


def remove(model: str, root: Path = REPO_ROOT, models_dir: Path | None = None) -> None:
    repo, fname, sha, size, local, _ = MODELS[model]
    p = (models_dir / fname) if models_dir else root / local
    if p.exists():
        p.unlink()


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="List the laptop-queue models with link, file name, size and SHA-256 (default), "
                                             "or --check what is already in place. Changes nothing.")
    ap.add_argument("--check", action="store_true", help="say for each model whether a correct file is already in place")
    ap.add_argument("--machine", default="laptop")
    a = ap.parse_args(argv)
    for m in machine_models(a.machine):
        repo, fname, sha, size, local, _ = MODELS[m]
        print(f"{m}\n  link:     {url_for(m)}\n  file:     {fname}\n  size:     {size} bytes ({size / 1e9:.2f} GB)\n"
              f"  SHA-256:  {sha}\n  put it in: {local}")
        if a.check:
            p = REPO_ROOT / local
            print("  in place: " + ("OK, SHA-256 matches" if verified(m) else
                                    "WRONG FILE (does not match; it will be deleted and downloaded again)" if p.exists() else "missing"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
