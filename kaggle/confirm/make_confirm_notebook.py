"""Builds kaggle/confirm/confirm_runner.ipynb: the Kaggle 2x T4 runner for the confirmation round's MiniCPM pair (PLAN_CONFIRM.md).

The notebook gets the code from the private repo-archive dataset (kaggle/make_repo_archive.py, made from the plan-confirm-v1 commit),
builds the main study's run environment (kaggle/kaggle_install.build_env: Python 3.12.12 + llama-cpp-python 0.3.35, verified),
restores finished trials from earlier sessions' outputs (checksum-verified), runs one model per GPU (scripts/confirm/kaggle_lane.py),
and exports every finished trial with SHA256SUMS. Rebuild: python kaggle/confirm/make_confirm_notebook.py"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "kaggle" / "confirm" / "confirm_runner.ipynb"


def md(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t.strip("\n").splitlines(keepends=True)}


def code(t):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n").splitlines(keepends=True)}


CELLS = [
    md("""
# Confirmation round (plan-confirm-v1): Kaggle runner for minicpm4-8b -> minicpm4.1-8b

**Before running:** Settings -> Accelerator = *GPU T4 x2*, Internet = *On*. Add as Input the private code dataset made with
`python kaggle/make_repo_archive.py --out kaggle_repo.zip` **from the plan-confirm-v1 commit**. In every later session also add the
previous session's output (Add Input -> Notebooks -> this notebook) so finished trials are restored and never redone.
Run all cells. At the end download `/kaggle/working/export` (Output tab), then on the laptop:
`python -m scripts.confirm.import_kaggle <unzipped export folder> --apply`.

One model per GPU, both in this one session (same machine). No new trial starts after `SESSION_BUDGET_HOURS`; a trial still
running at `HARD_LIMIT_HOURS` is stopped and stays incomplete. Runs end at the plan deadline, 2026-12-10 23:59 IST.
"""),
    code("""
# ---- 1. Settings (edit nothing unless the coordinator says so) ----------------
SESSION_BUDGET_HOURS = 11.0          # no NEW trial starts after this (Kaggle stops sessions at 12 h)
HARD_LIMIT_HOURS = 11.75             # a trial still running now is stopped (incomplete, redone next session)
PINNED_LLAMA_CPP = "0.3.35"          # the main study's version (never a different one)
ALLOW_PYTHON_MISMATCH = False
EXPECTED_PLAN = "plan-confirm-v1"
"""),
    code("""
# ---- 2. Hardware: two Tesla T4 ----------------------------------------------------
import subprocess, time, sys, json, shutil, zipfile
from pathlib import Path
SESSION_START = time.time()
gpus = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout
print(gpus)
assert len([l for l in gpus.splitlines() if l.strip()]) == 2 and gpus.count("T4") == 2, "need exactly 2 x Tesla T4 (GPU T4 x2)"
"""),
    code("""
# ---- 3. Code from the repo-archive dataset (plan-confirm-v1 commit) ----------------
REPO = Path("/kaggle/working/repo")
src = None
for p in sorted(Path("/kaggle/input").rglob("plan_confirm.py")):
    if p.parent.name == "confirm" and p.parent.parent.name == "scripts":
        src = p.parents[2]; break
if src is None:
    for z in sorted(Path("/kaggle/input").rglob("*.zip")):
        with zipfile.ZipFile(z) as zf:
            if any(n.endswith("scripts/confirm/plan_confirm.py") for n in zf.namelist()):
                zf.extractall("/kaggle/working/_repo_unzip")
                src = next(Path("/kaggle/working/_repo_unzip").rglob("plan_confirm.py")).parents[2]; break
assert src is not None, "code dataset not found: attach the kaggle_repo.zip dataset made from the plan-confirm-v1 commit"
if REPO.exists():
    shutil.rmtree(REPO)
shutil.copytree(src, REPO)
sys.path.insert(0, str(REPO))
from scripts.confirm import plan_confirm as P
assert P.PLAN_ID == EXPECTED_PLAN, f"code dataset is {P.PLAN_ID}, expected {EXPECTED_PLAN}"
REPO_COMMIT = (REPO / "REPO_COMMIT.txt").read_text().strip() if (REPO / "REPO_COMMIT.txt").exists() else None
print("code:", src, "| commit:", REPO_COMMIT, "| Kaggle units:", len(P.units("kaggle")))
"""),
    code("""
# ---- 4. Run environment = the main study's (Python 3.12.12 venv + llama-cpp-python 0.3.35) ----
sys.path.insert(0, str(REPO / "kaggle"))
import kaggle_install as ki
ENV = ki.build_env(PINNED_LLAMA_CPP, allow_python_mismatch=ALLOW_PYTHON_MISMATCH)
print(ENV.info["how"], "|", ENV.info["message"], "| python:", ENV.python)
"""),
    code("""
# ---- 5. Restore finished trials from earlier sessions (checksum-verified) ----------
EXPORT = Path("/kaggle/working/export"); EXPORT.mkdir(parents=True, exist_ok=True)
MODELS_DIR = Path("/kaggle/temp/models") if Path("/kaggle/temp").exists() else Path("/tmp/models")
for sums in sorted({p.parent for p in Path("/kaggle/input").rglob("SHA256SUMS_*.txt")}):
    for dest in (REPO, EXPORT):
        r = subprocess.run([ENV.python, "-m", "scripts.confirm.import_kaggle", str(sums), "--dest", str(dest), "--apply"],
                           cwd=REPO, capture_output=True, text=True, env={**__import__("os").environ, **ENV.env})
        print(r.stdout.strip() or r.stderr.strip())
        assert r.returncode == 0, "restore refused (see message): do not continue; tell the coordinator"
sys.path.insert(0, str(REPO))
from scripts.confirm.kaggle_lane import write_sums
for m in P.machine_models("kaggle"):
    write_sums(EXPORT, m)
from scripts.confirm.run_unit import is_done
for m in P.machine_models("kaggle"):
    us = [u for u in P.units("kaggle") if u["model"] == m]
    print(m, sum(is_done(u, REPO) for u in us), "of", len(us), "trials complete")
"""),
    code("""
# ---- 6. Run: one model per GPU ------------------------------------------------------
import os
stop, hard = SESSION_START + SESSION_BUDGET_HOURS * 3600, SESSION_START + HARD_LIMIT_HOURS * 3600
procs = []
for gpu, model in enumerate(P.machine_models("kaggle")):
    procs.append(subprocess.Popen([ENV.python, "-m", "scripts.confirm.kaggle_lane", "--model", model, "--gpu", str(gpu),
                                   "--models-dir", str(MODELS_DIR), "--export", str(EXPORT), "--stop-epoch", str(stop),
                                   "--hard-epoch", str(hard)], cwd=REPO, env={**os.environ, **ENV.env}))
while any(p.poll() is None for p in procs):
    time.sleep(120)
    for f in sorted(EXPORT.glob("events_*.jsonl")):
        last = f.read_text().strip().splitlines()[-1:]
        print(time.strftime("%H:%M"), f.name, last)
print("lane exit codes:", [p.returncode for p in procs])
"""),
    code("""
# ---- 7. Summary ---------------------------------------------------------------------
for m in P.machine_models("kaggle"):
    us = [u for u in P.units("kaggle") if u["model"] == m]
    print(m, sum(is_done(u, REPO) for u in us), "of", len(us), "trials complete")
print("Download /kaggle/working/export (Output tab). Laptop: python -m scripts.confirm.import_kaggle <export folder> --apply")
print("If trials remain: run this notebook again with this version's output attached as an extra Input.")
"""),
]

nb = {"cells": CELLS, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
OUT.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print("wrote", OUT.relative_to(ROOT))
