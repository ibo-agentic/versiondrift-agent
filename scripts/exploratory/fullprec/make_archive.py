"""EXPLORATORY / POST HOC. Build the small code archive for the full-precision Kaggle notebook (upload it as a PRIVATE dataset).

    python -m scripts.exploratory.fullprec.make_archive [--out C:/kx/fullprec_repo.zip] [--allow-dirty]

Contents (nothing else, no results, no models, no keys): upgradecanary/, data/bfcl_tasks.jsonl, scripts/__init__.py,
scripts/exploratory/__init__.py and scripts/exploratory/fullprec/*.py + references.json, plus REPO_COMMIT.txt (HEAD hash) and
FILES.sha256. It refuses to build while any of these paths has uncommitted changes (so the notebook's code is exactly a commit)."""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import zipfile
from pathlib import Path

from .plan import REPO_ROOT

PATHS = ["upgradecanary", "data/bfcl_tasks.jsonl", "scripts/__init__.py", "scripts/exploratory/__init__.py", "scripts/exploratory/fullprec"]
SKIP_DIRS = {"__pycache__"}
SKIP_FILES = {"estimate.json", "local_glue_check.py"}


def files() -> list[Path]:
    out = []
    for rel in PATHS:
        p = REPO_ROOT / rel
        if p.is_file():
            out.append(p)
        else:
            out += [f for f in sorted(p.rglob("*")) if f.is_file() and not (set(f.parts) & SKIP_DIRS) and f.suffix != ".pyc" and f.name not in SKIP_FILES]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="C:/kx/fullprec_repo.zip")
    ap.add_argument("--allow-dirty", action="store_true")
    a = ap.parse_args(argv)
    git = lambda *x: subprocess.run(["git", *x], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.strip()
    commit = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain", "--", *PATHS)
    if dirty and not a.allow_dirty:
        print("these paths have uncommitted or untracked changes; commit them first (or --allow-dirty):\n" + dirty, file=sys.stderr)
        return 1
    fs = files()
    sums = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(REPO_ROOT).as_posix()}\n" for f in fs)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in fs:
            z.write(f, f.relative_to(REPO_ROOT).as_posix())
        z.writestr("REPO_COMMIT.txt", commit + ("\nDIRTY (built with --allow-dirty)\n" if dirty else "\n"))
        z.writestr("FILES.sha256", sums)
    print(f"wrote {out} ({out.stat().st_size / 1e6:.2f} MB, {len(fs)} files), commit {commit}{' (DIRTY)' if dirty else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
