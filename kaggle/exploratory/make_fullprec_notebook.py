"""Builds kaggle/exploratory/fullprec.ipynb (EXPLORATORY / POST HOC, plan analysis/exploratory/FULLPREC_PLAN.md).
Rebuild: python kaggle/exploratory/make_fullprec_notebook.py"""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "fullprec.ipynb"


def md(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t.strip("\n").splitlines(keepends=True)}


def code(t):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": t.strip("\n").splitlines(keepends=True)}


CELLS = [
    md("""
# EXPLORATORY / POST HOC: full-precision (fp16) check of the Qwen2.5-3B -> Qwen3-4B flip

Plan and decision rule: `analysis/exploratory/FULLPREC_PLAN.md` (committed before this notebook is run). Official Hugging Face weights
`Qwen/Qwen2.5-3B-Instruct` and `Qwen/Qwen3-4B` in fp16, Hugging Face transformers, `bfcl_simple` (100 tasks), conditions D and F2,
3 trials each (greedy + 2 sampled). 9 units of 300 records. Nothing else runs.

**Settings (right panel):** Accelerator = *GPU T4 x2* (one T4 also works, the lanes then run one after the other), Internet = *On*.
**Add Input:** the private dataset made from `fullprec_repo.zip`. Run all cells (or *Save & Run All*). Then download the Output
(`fullprec_results.zip`). Expected: about 1.5 to 3.5 hours.
"""),
    code("""
# ---- 1. Settings ---------------------------------------------------------------------
SMOKE_FIRST = True        # 2-task smoke test of each model into a separate folder before the real run (about 10 min incl. downloads)
RUN_FULL = True           # set False to stop after the preflight and smoke test
"""),
    code("""
# ---- 2. Hardware and code ------------------------------------------------------------
import os, sys, subprocess, shutil, glob, json, time, hashlib, zipfile
from pathlib import Path
T0 = time.time()
gpus = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True).stdout
print(gpus)
GPU_IDS = [l.split(":")[0].replace("GPU", "").strip() for l in gpus.splitlines() if "T4" in l]
assert GPU_IDS, "no Tesla T4 visible: set Accelerator to GPU T4 x2 (or T4)"
REPO = Path("/kaggle/working/repo")
if REPO.exists():
    shutil.rmtree(REPO)
src = None
for z in glob.glob("/kaggle/input/**/fullprec_repo.zip", recursive=True):
    with zipfile.ZipFile(z) as zf:
        zf.extractall(REPO)
    src = REPO
if src is None:   # Kaggle may have unpacked the zip already; the mount can be nested (/kaggle/input/datasets/<owner>/<name>/)
    for d in glob.glob("/kaggle/input/**/upgradecanary", recursive=True):
        if (Path(d).parent / "FILES.sha256").is_file():
            src = Path(d).parent
            break
if src is None:
    print("contents of /kaggle/input:", sorted(glob.glob("/kaggle/input/*") + glob.glob("/kaggle/input/*/*"))[:20])
    raise SystemExit("the code dataset is not attached (Add Input -> your private dataset made from fullprec_repo.zip)")
if src != REPO:
    shutil.copytree(src, REPO)
print("code from", src, "| commit:", (REPO / "REPO_COMMIT.txt").read_text().strip())
bad = [l for l in (REPO / "FILES.sha256").read_text().splitlines() if hashlib.sha256((REPO / l.split("  ", 1)[1]).read_bytes()).hexdigest() != l.split("  ", 1)[0]]
assert not bad, f"archive files changed: {bad[:3]}"
os.chdir(REPO)
sys.path.insert(0, str(REPO))
os.environ["HF_HOME"] = "/kaggle/temp/hf"            # model weights stay out of the saved output
os.environ["TOKENIZERS_PARALLELISM"] = "false"
"""),
    code("""
# ---- 3. Libraries (Kaggle's own torch is kept; transformers must be >= 4.51 for Qwen3) -------------
import importlib
def ver(m):
    try:
        return importlib.import_module(m).__version__
    except Exception:
        return None
tv = ver("transformers")
from packaging.version import Version
if tv is None or Version(tv) < Version("4.51"):
    print("installing transformers >= 4.51 (was", tv, ")")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers>=4.51"], check=True)
for m in ("torch", "transformers", "numpy", "yaml"):
    print(m, ver(m))
import torch
print("CUDA", torch.cuda.is_available(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
assert torch.cuda.is_available()
"""),
    code("""
# ---- 4. Preflight A: the Hugging Face chat template renders exactly what the llama.cpp runs sent (900 renderings) ----
r = subprocess.run([sys.executable, "-m", "scripts.exploratory.fullprec.check_templates"], capture_output=True, text=True)
print(r.stdout[-600:], r.stderr[-400:])
assert r.returncode == 0, "template renderings differ from the GGUF templates: STOP and tell the coordinator"
"""),
    code("""
# ---- 5. Preflight B: smoke test (2 tasks x 3 conditions per model, separate folder, not exported) ----------
if SMOKE_FIRST:
    smoke = ["D/qwen2.5-3b/bfcl_simple/t01", "D/qwen3-4b/bfcl_simple/t01", "F2/qwen3-4b/bfcl_simple/t01"]
    for uid in smoke:
        lane = "gpu1" if not uid.startswith("D/qwen3") else "gpu0"
        r = subprocess.run([sys.executable, "-m", "scripts.exploratory.fullprec.run_lane", lane, "--only", uid, "--limit-tasks", "2",
                            "--results", "smoke_fullprec"], capture_output=True, text=True, env={**os.environ, "CUDA_VISIBLE_DEVICES": GPU_IDS[0]})
        print(uid, "exit", r.returncode, r.stdout[-300:], r.stderr[-600:])
        assert r.returncode == 0, "smoke test failed: STOP and tell the coordinator"
    for f in sorted(glob.glob("smoke_fullprec/*/*/*/*/*/raw_outputs.jsonl")):
        rows = [json.loads(l) for l in open(f, encoding="utf-8")]
        print(f.split("/")[1:3], [(x["condition"], (x["raw_output"] or "")[:60].replace("\\n", " "), x["truncated"]) for x in rows[:3]])
    shutil.rmtree("smoke_fullprec", ignore_errors=True)
"""),
    code("""
# ---- 6. The real run: lane gpu0 on the first T4, lane gpu1 on the second (or one after the other with one T4) -------
if not RUN_FULL:
    raise SystemExit("RUN_FULL = False: stopped after the preflight")
lanes = {"gpu0": GPU_IDS[0], "gpu1": GPU_IDS[1] if len(GPU_IDS) > 1 else GPU_IDS[0]}
procs = {}
logs = {}
for lane, gid in lanes.items():
    logs[lane] = open(f"/kaggle/working/lane_{lane}.log", "w")
    cmd = [sys.executable, "-u", "-m", "scripts.exploratory.fullprec.run_lane", lane]
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": gid}
    if len(GPU_IDS) > 1:
        procs[lane] = subprocess.Popen(cmd, stdout=logs[lane], stderr=subprocess.STDOUT, env=env)
    else:                                              # one GPU: lanes in turn
        subprocess.run(cmd, stdout=logs[lane], stderr=subprocess.STDOUT, env=env)
codes = {l: (p.wait() if p else 0) for l, p in procs.items()} if procs else {}
for lane in lanes:
    print("=====", lane); print(open(f"/kaggle/working/lane_{lane}.log").read()[-1500:])
print("exit codes", codes, f"| elapsed {(time.time() - T0) / 3600:.2f} h")
"""),
    code("""
# ---- 7. Check and export ---------------------------------------------------------------------------------
RES = REPO / "results_exploratory" / "fullprec"
ref = json.loads((REPO / "scripts/exploratory/fullprec/references.json").read_text(encoding="utf-8"))["prompts"]
done = 0
for st in sorted(RES.glob("*/*/*/t*/_status.json")):
    s = json.loads(st.read_text())
    ok = s.get("completed") and s.get("num_records") == 300
    raw = [json.loads(l) for l in open(st.parent / s["run_id"] / "raw_outputs.jsonl", encoding="utf-8")] if ok else []
    bad = sum(r["prompt_sha256"] != ref[f"{r['task_id']}|{r['condition']}"]["prompt_sha256"] for r in raw)
    trunc = sum(bool(r["truncated"]) for r in raw)
    print(s["id"], "completed" if ok else "INCOMPLETE", len(raw), "records | prompt hash mismatches:", bad, "| truncated:", trunc)
    done += bool(ok) and bad == 0
print(f"{done} of 9 units complete")
EXP = Path("/kaggle/working/export")
shutil.rmtree(EXP, ignore_errors=True)
shutil.copytree(RES, EXP / "results_exploratory" / "fullprec")
(EXP / "ENV.json").write_text(json.dumps({"commit": (REPO / "REPO_COMMIT.txt").read_text().strip(), "torch": ver("torch"), "transformers": ver("transformers"),
                                          "gpus": [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())], "elapsed_h": (time.time() - T0) / 3600}, indent=1))
sums = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(EXP).as_posix()}\\n" for p in sorted(EXP.rglob("*")) if p.is_file() and p.name != "SHA256SUMS")
(EXP / "SHA256SUMS").write_text(sums)
shutil.make_archive("/kaggle/working/fullprec_results", "zip", EXP)
print("wrote /kaggle/working/fullprec_results.zip", os.path.getsize("/kaggle/working/fullprec_results.zip") / 1e6, "MB")
"""),
]

nb = {"cells": CELLS, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}, "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 5}
OUT.write_text(json.dumps(nb, indent=1), encoding="utf-8")
print("wrote", OUT)
