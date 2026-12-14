"""Builds kaggle/confirm/confirm_runner.ipynb: the Kaggle 2x T4 runner for the confirmation round's MiniCPM pair (PLAN_CONFIRM.md).

The pair runs as up to 8 parallel shards on 4 Kaggle accounts, 2 sessions at once per account (DEVIATIONS.md, 2026-12-14); each notebook run is ONE shard
(SHARD_K) and uses both T4 GPUs, one lane per GPU (scripts/confirm/shards.py, scripts/confirm/kaggle_lane.py).
The notebook gets the code from the private repo-archive dataset (kaggle/make_repo_archive.py, made from the commit named in the
dataset's REPO_COMMIT.txt), builds the main study's run environment (kaggle/kaggle_install.build_env: Python 3.12.12 +
llama-cpp-python 0.3.35, verified), restores finished trials of this shard from earlier sessions' outputs (checksum-verified),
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
# Confirmation round (plan-confirm-v1): Kaggle runner for minicpm4-8b -> minicpm4.1-8b, one shard per session

**Before running:** in the settings cell below set `SHARD_K` to your shard number (1 to 8, given to you by the coordinator).
Settings -> Accelerator = *GPU T4 x2*, Internet = *On*. Add as Input the private code dataset (`kaggle_repo.zip`, built from the
commit named in its `REPO_COMMIT.txt`; DEVIATIONS.md 2026-12-14). In every later session of the same shard also add the
previous session's output (Add Input -> Notebooks -> this notebook) so finished trials are restored and never redone.
Run all cells (or *Save & Run All*). At the end download `/kaggle/working/export` (Output tab) and send it to the coordinator.
The coordinator imports it on the laptop with `python -m scripts.confirm.import_kaggle <shard export folders> --apply`.

Your shard is a fixed share of the 210 MiniCPM trials (`scripts/confirm/shards.py`), run on both GPUs: one lane per GPU. Every trial
is built by the same code, seeds, prompts and settings whichever shard it is in. No new trial starts after `SESSION_BUDGET_HOURS`;
a trial still running at `HARD_LIMIT_HOURS` is stopped and stays incomplete. Runs end at the stop date, **2026-12-16 23:59 IST**.
"""),
    code("""
# ---- 1. Settings: set SHARD_K only ---------------------------------------------------
SHARD_K = None                       # <-- YOUR SHARD NUMBER, 1 to 8 (the coordinator tells you), e.g.  SHARD_K = 3
SHARD_N = 8                         # do not change (8 shards in all)
SESSION_BUDGET_HOURS = 11.0          # no NEW trial starts after this (Kaggle stops sessions at 12 h)
HARD_LIMIT_HOURS = 11.75             # a trial still running now is stopped (incomplete, redone next session)
PINNED_LLAMA_CPP = "0.3.35"          # the main study's version (never a different one)
ALLOW_PYTHON_MISMATCH = False
EXPECTED_PLAN = "plan-confirm-v1"
EXPECTED_DEADLINE_UTC = "2026-12-16T18:29:00+00:00"   # 2026-12-16 23:59 IST; the code dataset must carry this stop date
assert isinstance(SHARD_K, int) and 1 <= SHARD_K <= SHARD_N, "set SHARD_K above to your shard number (1 to 8), then run again"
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
# ---- 3. Code from the repo-archive dataset (commit named in REPO_COMMIT.txt) --------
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
assert src is not None, "code dataset not found: attach the kaggle_repo.zip dataset the coordinator gave you"
if REPO.exists():
    shutil.rmtree(REPO)
shutil.copytree(src, REPO)
sys.path.insert(0, str(REPO))
from scripts.confirm import plan_confirm as P
from scripts.confirm import shards as SH
assert P.PLAN_ID == EXPECTED_PLAN, f"code dataset is {P.PLAN_ID}, expected {EXPECTED_PLAN}"
assert P.DEADLINE_UTC.isoformat() == EXPECTED_DEADLINE_UTC, f"code dataset has stop date {P.DEADLINE_UTC.isoformat()}: it is an old build; ask the coordinator for the new dataset"
REPO_COMMIT = (REPO / "REPO_COMMIT.txt").read_text().strip() if (REPO / "REPO_COMMIT.txt").exists() else None
LANES = [SH.lane_units(SHARD_N, SHARD_K, g) for g in (0, 1)]
print("code:", src, "| commit:", REPO_COMMIT, "| Kaggle units in the plan:", len(P.units("kaggle")))
print(f"shard {SHARD_K} of {SHARD_N}: GPU0 {len(LANES[0])} trials, GPU1 {len(LANES[1])} trials; stop date {P.DEADLINE_UTC.isoformat()}")
"""),
    code("""
# ---- 4. Run environment = the main study's (Python 3.12.12 venv + llama-cpp-python 0.3.35) ----
sys.path.insert(0, str(REPO / "kaggle"))
import kaggle_install as ki
ENV = ki.build_env(PINNED_LLAMA_CPP, allow_python_mismatch=ALLOW_PYTHON_MISMATCH)
print(ENV.info["how"], "|", ENV.info["message"], "| python:", ENV.python)
"""),
    code("""
# ---- 5. Restore this shard's finished trials from earlier sessions (checksum-verified) ----------
EXPORT = Path("/kaggle/working/export"); EXPORT.mkdir(parents=True, exist_ok=True)
MODELS_DIR = Path("/kaggle/temp/models") if Path("/kaggle/temp").exists() else Path("/tmp/models")
for sums in sorted({p.parent for p in Path("/kaggle/input").rglob("SHA256SUMS_*.txt")}):
    for dest in (REPO, EXPORT):
        r = subprocess.run([ENV.python, "-m", "scripts.confirm.import_kaggle", str(sums), "--dest", str(dest), "--apply",
                            "--shards", str(SHARD_N), "--shard", str(SHARD_K)],
                           cwd=REPO, capture_output=True, text=True, env={**__import__("os").environ, **ENV.env})
        print(r.stdout.strip() or r.stderr.strip())
        assert r.returncode == 0, "restore refused (see message): do not continue; send the message to the coordinator"
sys.path.insert(0, str(REPO))
from scripts.confirm.kaggle_lane import write_lane_sums, lane_tag
for g in (0, 1):
    write_lane_sums(EXPORT, lane_tag(SHARD_N, SHARD_K, g), LANES[g])
from scripts.confirm.run_unit import is_done
for g in (0, 1):
    print(f"GPU{g}:", sum(is_done(u, REPO) for u in LANES[g]), "of", len(LANES[g]), "trials complete")
"""),
    code("""
# ---- 6. Run: one lane per GPU ----------------------------------------------------------
import os
stop, hard = SESSION_START + SESSION_BUDGET_HOURS * 3600, SESSION_START + HARD_LIMIT_HOURS * 3600
procs = []
for gpu in (0, 1):
    procs.append(subprocess.Popen([ENV.python, "-m", "scripts.confirm.kaggle_lane", "--shards", str(SHARD_N), "--shard", str(SHARD_K),
                                   "--gpu", str(gpu), "--models-dir", str(MODELS_DIR), "--export", str(EXPORT),
                                   "--stop-epoch", str(stop), "--hard-epoch", str(hard)], cwd=REPO, env={**os.environ, **ENV.env}))
while any(p.poll() is None for p in procs):
    time.sleep(120)
    for f in sorted(EXPORT.glob("events_*.jsonl")):
        last = f.read_text().strip().splitlines()[-1:]
        print(time.strftime("%H:%M"), f.name, last)
print("lane exit codes:", [p.returncode for p in procs])
"""),
    code("""
# ---- 7. Summary ---------------------------------------------------------------------
for g in (0, 1):
    print(f"GPU{g}:", sum(is_done(u, REPO) for u in LANES[g]), "of", len(LANES[g]), "trials complete")
print(f"Download /kaggle/working/export (Output tab) and send it to the coordinator (shard {SHARD_K}).")
print("If trials remain: run this notebook again, with this version's output attached as an extra Input.")
"""),
]

nb = {"cells": CELLS, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
OUT.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print("wrote", OUT.relative_to(ROOT))
