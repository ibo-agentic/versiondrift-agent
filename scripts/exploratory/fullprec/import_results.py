"""EXPLORATORY / POST HOC. Bring the Kaggle export back into results_exploratory/fullprec/ (dry run unless --apply).

    python -m scripts.exploratory.fullprec.import_results C:/path/fullprec_results.zip            # check only
    python -m scripts.exploratory.fullprec.import_results C:/path/fullprec_results.zip --apply    # copy

Checks: every file of SHA256SUMS matches; all 9 units present with _status.json completed = true, this plan id and exactly 300
records; every stored prompt hash equals references.json; no unit already present locally is overwritten (a different copy of an
existing unit is an error). Nothing under results/, results_smoke/, results_v2/, results_v3/ or results_confirm/ is touched."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from .plan import PLAN_ID, REPO_ROOT, RESULTS, units


def verify(src: Path) -> list[str]:
    problems = []
    sums = src / "SHA256SUMS"
    if not sums.exists():
        return ["SHA256SUMS missing"]
    for line in sums.read_text(encoding="utf-8").splitlines():
        h, _, rel = line.partition("  ")
        f = src / rel
        if not f.exists():
            problems.append(f"missing file {rel}")
        elif hashlib.sha256(f.read_bytes()).hexdigest() != h:
            problems.append(f"checksum mismatch {rel}")
    if problems:                                     # do not parse files that already failed the checksum
        return problems
    ref = json.loads((Path(__file__).with_name("references.json")).read_text(encoding="utf-8"))["prompts"]
    for u in units():
        d = src / u["output_dir"]
        try:
            st = json.loads((d / "_status.json").read_text(encoding="utf-8"))
        except Exception:
            problems.append(f"{u['id']}: no _status.json")
            continue
        if not (st.get("completed") and st.get("plan") == PLAN_ID and st.get("num_records") == u["expected_records"]):
            problems.append(f"{u['id']}: not completed / wrong plan / wrong record count")
            continue
        raw = d / st["run_id"] / "raw_outputs.jsonl"
        bad = n = 0
        for line in open(raw, encoding="utf-8"):
            r = json.loads(line)
            n += 1
            bad += r["prompt_sha256"] != ref[f"{r['task_id']}|{r['condition']}"]["prompt_sha256"]
        if n != u["expected_records"] or bad:
            problems.append(f"{u['id']}: {bad} prompt hashes differ from the llama.cpp runs ({n} records)")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("zip")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dest", default=str(REPO_ROOT))
    a = ap.parse_args(argv)
    tmp = Path(tempfile.mkdtemp(prefix="fp", dir="C:/kx" if Path("C:/kx").exists() else None))
    try:
        with zipfile.ZipFile(a.zip) as z:
            z.extractall(tmp)
        roots = [p for p in [tmp, *tmp.iterdir()] if (p / "SHA256SUMS").exists()]
        if not roots:
            print("no SHA256SUMS in the zip")
            return 1
        src = roots[0]
        problems = verify(src)
        dest = Path(a.dest)
        for u in units():
            tgt = dest / u["output_dir"]
            if tgt.exists() and (tgt / "_status.json").exists():
                problems.append(f"{u['id']}: already present locally (not overwritten)")
        print("PROBLEMS:\n  " + "\n  ".join(problems) if problems else "all checks passed: 9 of 9 units complete, checksums and prompt hashes match")
        if problems or not a.apply:
            return 1 if problems else 0
        shutil.copytree(src / "results_exploratory" / "fullprec", dest / RESULTS, dirs_exist_ok=True)
        print(f"copied into {dest / RESULTS}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
