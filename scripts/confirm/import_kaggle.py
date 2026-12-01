"""Restore / import exported confirmation-round trials (Kaggle sessions -> next session, or Kaggle -> laptop).

    python -m scripts.confirm.import_kaggle <folder with SHA256SUMS_*.txt> [--dest <repo root>] [--apply]

Every file listed in SHA256SUMS_<model>.txt must exist and match; a unit is imported only if its _status.json says completed for
plan-confirm-v1 with the expected record count, and only if the destination does not already hold a complete copy. Anything that
does not match is refused (listed), nothing is overwritten. Without --apply it only reports."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from .plan_confirm import PLAN_ID, REPO_ROOT, units
from .run_unit import is_done


def verify(folder: Path) -> tuple[list[dict], list[str]]:
    problems, ok_units = [], []
    sums = sorted(folder.rglob("SHA256SUMS_*.txt"))
    if not sums:
        return [], [f"{folder}: no SHA256SUMS_*.txt"]
    base = sums[0].parent
    listed = {}
    for s in sums:
        for line in s.read_text(encoding="utf-8").splitlines():
            if line.strip():
                h, rel = line.split("  ", 1)
                listed[rel] = h
    for rel, h in listed.items():
        p = base / rel
        if not p.exists():
            problems.append(f"{rel}: listed but missing")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != h:
            problems.append(f"{rel}: checksum mismatch")
    for u in units("kaggle"):
        st = base / u["output_dir"] / "_status.json"
        if not st.exists():
            continue
        if f"{u['output_dir']}/_status.json" not in listed:
            problems.append(f"{u['id']}: _status.json is not covered by a checksum list")
            continue
        s = json.loads(st.read_text(encoding="utf-8"))
        if s.get("plan") == PLAN_ID and s.get("completed") and s.get("num_records") == u["expected_records"]:
            ok_units.append({**u, "_src": base / u["output_dir"]})
    return ok_units, problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder")
    ap.add_argument("--dest", default=str(REPO_ROOT))
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    dest = Path(a.dest)
    ok, problems = verify(Path(a.folder))
    if problems:
        print("REFUSED:\n  " + "\n  ".join(problems))
        return 1
    new = [u for u in ok if not is_done(u, dest)]
    print(f"{len(ok)} complete units verified; {len(new)} not yet in {dest}")
    if a.apply:
        for u in new:
            tgt = dest / u["output_dir"]
            if tgt.exists():
                shutil.rmtree(tgt)
            shutil.copytree(u["_src"], tgt)
        print(f"imported {len(new)} units")
    return 0


if __name__ == "__main__":
    sys.exit(main())
