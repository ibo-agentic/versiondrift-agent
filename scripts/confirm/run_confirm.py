"""Laptop runner for the confirmation round (PLAN_CONFIRM.md): one runner at a time, fixed order, disk plan, deadline.

    python -m scripts.confirm.run_confirm --dry-run        # queue, estimate, what is done; changes nothing
    python -m scripts.confirm.run_confirm                  # run (resumable: finished trials are skipped)

- One runner: a lock file (results_confirm/_runner.lock with the PID) refuses a second copy.
- Order: plan_confirm.units('laptop'). Each unit runs in its own process (scripts.confirm.run_unit).
- Disk: a model is downloaded (SHA-256 checked) before its first unit and deleted after its last unit.
- Deadline 2026-12-10 23:59 IST: no unit starts after it, and a unit still running at it is stopped (its trial is incomplete
  and is quarantined, never reported).
- A failed unit stops the run (so nothing is silently skipped); the next start resumes from the saved trials.
- Every start, crash, resume and download is logged to results_confirm/events.jsonl; crashes and resumes are also appended to
  DEVIATIONS.md (section "Confirmation round (plan-confirm-v1): run events")."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import fetch
from .plan_confirm import DEADLINE_LABEL, DEADLINE_UTC, PLAN_ID, REPO_ROOT, RESULTS, disk_plan, estimated_minutes, units
from .run_unit import is_done

DEV_HEADER = "## Confirmation round (plan-confirm-v1): run events"


def now():
    return datetime.now(timezone.utc)


def event(root: Path, kind: str, msg: str, deviation: bool = False) -> None:
    rec = {"utc": now().isoformat(timespec="seconds"), "plan": PLAN_ID, "kind": kind, "msg": msg}
    p = root / RESULTS / "events.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")
    print(f"[{rec['utc']}] {kind}: {msg}", flush=True)
    if deviation:
        dev = root / "DEVIATIONS.md"
        text = dev.read_text(encoding="utf-8") if dev.exists() else ""
        add = ("" if DEV_HEADER in text else f"\n\n{DEV_HEADER}\n\nWritten by scripts/confirm/run_confirm.py; facts only.\n") + \
              f"\n- {rec['utc']} ({kind}): {msg}"
        with open(dev, "a", encoding="utf-8") as fh:
            fh.write(add)


class Lock:
    def __init__(self, root: Path):
        self.p = root / RESULTS / "_runner.lock"

    def __enter__(self):
        self.p.parent.mkdir(parents=True, exist_ok=True)
        if self.p.exists():
            pid = self.p.read_text().strip()
            raise SystemExit(f"another confirmation runner holds {self.p} (PID {pid}); only one runner at a time. "
                             "If no runner is running, delete the lock file by hand.")
        self.p.write_text(str(os.getpid()))
        return self

    def __exit__(self, *a):
        self.p.unlink(missing_ok=True)


def queue_status(root: Path, machine: str = "laptop"):
    q = units(machine)
    done = [u for u in q if is_done(u, root)]
    todo = [u for u in q if not is_done(u, root)]
    return q, done, todo


def main(argv=None, root: Path = REPO_ROOT) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    q, done, todo = queue_status(root)
    est = sum(estimated_minutes(u) for u in todo) / 60
    print(f"{PLAN_ID}: laptop queue {len(q)} units, {len(done)} complete, {len(todo)} to do, about {est:.1f} h left; "
          f"deadline {DEADLINE_UTC.isoformat()} ({DEADLINE_LABEL})")
    if a.dry_run:
        for step, model in disk_plan("laptop"):
            print(f"  {step:8s} {model}")
        return 0
    with Lock(root):
        event(root, "start", f"{len(done)} of {len(q)} units already complete")
        if done:
            event(root, "resume", f"resumed with {len(done)} finished trials kept; {len(todo)} to do", deviation=True)
        last = {}
        for i, u in enumerate(q):
            last[u["model"]] = i
        for i, u in enumerate(q):
            if is_done(u, root):
                if last[u["model"]] == i:
                    fetch.remove(u["model"], root)
                continue
            if now() >= DEADLINE_UTC:
                event(root, "deadline", f"deadline reached before {u['id']}; no further units are started", deviation=True)
                return 0
            if not fetch.verified(u["model"], root):
                event(root, "download", f"{u['model']}: downloading and checking SHA-256")
                try:
                    fetch.fetch(u["model"], root, log=lambda kind, msg: event(root, kind, msg), deadline=DEADLINE_UTC)
                except fetch.FetchError as e:
                    event(root, "crash", f"download failed: {e}", deviation=True)
                    return 1
            timeout = (DEADLINE_UTC - now()).total_seconds()
            try:
                rc = subprocess.run([sys.executable, "-m", "scripts.confirm.run_unit", u["id"]], cwd=root, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                event(root, "deadline", f"{u['id']} was still running at the deadline and was stopped; its trial is incomplete",
                      deviation=True)
                return 0
            if rc != 0:
                event(root, "crash", f"{u['id']} failed (exit {rc}); run stopped. Restart resumes from the saved trials.", deviation=True)
                return 1
            if last[u["model"]] == i:
                fetch.remove(u["model"], root)
                event(root, "delete", f"{u['model']}: all its units on this machine are complete; file deleted")
        event(root, "finish", "laptop queue complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
