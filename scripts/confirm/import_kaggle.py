"""Restore / import exported confirmation-round trials (Kaggle sessions -> next session, or Kaggle -> laptop).

    python -m scripts.confirm.import_kaggle <folder> [<folder> ...] [--dest <repo root>] [--apply] [--shards N --shard K]

Give one folder per shard export (or one parent folder holding several: every directory that contains SHA256SUMS_*.txt is one export).
Every file listed in the SHA256SUMS_*.txt of an export must exist and match, and every unit's _status.json must be listed.
The whole import is REFUSED (nothing is copied) if any of these holds:
  - a listed file is missing or its checksum differs, or a unit's _status.json is not covered by a checksum list;
  - a unit folder is not a Kaggle unit of this plan (another machine's unit, an unknown model, a typo in the path);
  - a unit's _status.json is from another plan or names another unit than its folder;
  - the same unit is complete in two exports (pass only the latest output of each shard: it already holds the earlier sessions).
A unit is imported only if its _status.json says completed for plan-confirm-v1 with the expected record count, and only if the
destination does not already hold a complete copy. Incomplete units are reported and left out. Nothing is overwritten.
Without --apply it only reports. --shards N --shard K (used by the Kaggle notebook when restoring an earlier session) keeps only
the units of that shard and ignores the rest."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

from .plan_confirm import PLAN_ID, REPO_ROOT, RESULTS, units
from .run_unit import is_done


def _kaggle_by_dir() -> dict[str, dict]:
    return {u["output_dir"]: u for u in units("kaggle")}


def export_roots(folder: Path) -> list[Path]:
    """Every directory under (and including) `folder` that holds SHA256SUMS_*.txt: one export each."""
    return sorted({p.parent for p in Path(folder).rglob("SHA256SUMS_*.txt")})


def verify_root(base: Path) -> tuple[list[dict], list[str], list[str]]:
    """(complete units, problems, incomplete unit ids) of ONE export folder."""
    problems, ok_units, incomplete = [], [], []
    listed = {}
    for s in sorted(base.glob("SHA256SUMS_*.txt")):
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
    by_dir = _kaggle_by_dir()
    for st in sorted((base / RESULTS).rglob("_status.json")) if (base / RESULTS).exists() else []:
        rel_dir = st.parent.relative_to(base).as_posix()
        u = by_dir.get(rel_dir)
        if u is None:
            problems.append(f"{rel_dir}: not a Kaggle unit of {PLAN_ID} (another machine's unit, an unknown model, or a wrong path)")
            continue
        if f"{rel_dir}/_status.json" not in listed:
            problems.append(f"{u['id']}: _status.json is not covered by a checksum list")
            continue
        try:
            s = json.loads(st.read_text(encoding="utf-8"))
        except ValueError:
            problems.append(f"{u['id']}: _status.json is not valid JSON")
            continue
        if s.get("plan") != PLAN_ID:
            problems.append(f"{u['id']}: _status.json is from plan {s.get('plan')!r}, not {PLAN_ID!r}")
            continue
        if s.get("id") not in (None, u["id"]):
            problems.append(f"{u['id']}: _status.json names another unit ({s.get('id')!r})")
            continue
        if s.get("completed") and s.get("num_records") == u["expected_records"]:
            ok_units.append({**u, "_src": base / u["output_dir"], "_root": base})
        else:
            incomplete.append(u["id"])
    return ok_units, problems, incomplete


def verify_many(folders: list[Path]) -> tuple[list[dict], list[str], list[str]]:
    roots, seen = [], set()
    for f in folders:
        found = export_roots(Path(f))
        if not found:
            roots_problem = f"{f}: no SHA256SUMS_*.txt"
            return [], [roots_problem], []
        for r in found:
            if r.resolve() not in seen:
                seen.add(r.resolve())
                roots.append(r)
    ok_all, problems, incomplete, first = [], [], [], {}
    for r in roots:
        ok, pr, inc = verify_root(r)
        problems += pr
        incomplete += inc
        for u in ok:
            if u["id"] in first:
                problems.append(f"{u['id']}: complete in two exports ({first[u['id']]} and {r}); pass only the latest output of each shard")
            else:
                first[u["id"]] = r
                ok_all.append(u)
    return ok_all, problems, incomplete


def verify(folder: Path) -> tuple[list[dict], list[str]]:
    ok, problems, _ = verify_many([Path(folder)])
    return ok, problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folders", nargs="+")
    ap.add_argument("--dest", default=str(REPO_ROOT))
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--shards", type=int)
    ap.add_argument("--shard", type=int)
    a = ap.parse_args(argv)
    dest = Path(a.dest)
    ok, problems, incomplete = verify_many([Path(f) for f in a.folders])
    if problems:
        print("REFUSED:\n  " + "\n  ".join(problems))
        return 1
    ignored = 0
    if a.shard is not None:
        from .shards import DEFAULT_SHARDS, shard_units
        mine = {u["id"] for u in shard_units(a.shards or DEFAULT_SHARDS, a.shard)}
        ignored = sum(1 for u in ok if u["id"] not in mine)
        ok = [u for u in ok if u["id"] in mine]
    new = [u for u in ok if not is_done(u, dest)]
    print(f"{len(ok)} complete units verified; {len(new)} not yet in {dest}"
          + (f"; {len(incomplete)} incomplete left out" if incomplete else "") + (f"; {ignored} of other shards ignored" if ignored else ""))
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
