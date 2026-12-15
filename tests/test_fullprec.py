"""EXPLORATORY / POST HOC full-precision check (plan: analysis/exploratory/FULLPREC_PLAN.md). No GPU, no model download.

Fake backend tests need nothing special; the sampler tests need numpy; the torch glue test needs torch + transformers + a cached Qwen
tokenizer and is skipped otherwise (it builds a tiny random model, so it checks plumbing only)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pytest
import yaml

from scripts.exploratory.fullprec import plan as P
from scripts.exploratory.fullprec.client import FullPrecClient
from scripts.exploratory.fullprec.run_lane import is_done, lane_units, run_unit
from scripts.exploratory.fullprec.sampling import llama_chain_logits, sample

ROOT = Path(__file__).resolve().parents[1]
REF = json.loads((ROOT / "scripts/exploratory/fullprec/references.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- the plan
def test_units_and_lanes():
    us = P.units()
    assert len(us) == 9 and len({u["id"] for u in us}) == 9
    assert {(u["condition"], u["model"]) for u in us} == {("D", "qwen2.5-3b"), ("D", "qwen3-4b"), ("F2", "qwen3-4b")}
    assert [u["temperature"] for u in us if u["model"] == "qwen3-4b" and u["condition"] == "D"] == [0.0, 0.7, 0.7]
    assert [u["trial_seed"] for u in us[:3]] == [1234, 1235, 1236]
    assert sum(len(lane_units(l)) for l in P.LANES) == 9
    assert sorted(u['id'] for l in P.LANES for u in lane_units(l)) == sorted(u['id'] for u in us)       # every unit in exactly one lane
    assert all(u["expected_records"] == 300 for u in us)
    assert all(u["output_dir"].startswith("results_exploratory/fullprec/") for u in us)


@pytest.mark.skipif(not (ROOT / "results_confirm/_generated_configs").exists(), reason="confirmation configs not present")
def test_settings_equal_the_confirmation_configs():
    """Every setting equals the stored llama.cpp config of the same unit except the keys that must differ."""
    gen = ROOT / "results_confirm/_generated_configs"
    for u in P.units():
        cond = u["condition"]
        stored = yaml.safe_load((gen / f"{cond}__{u['model']}__{P.SUITE}__t{u['trial']:02d}.yaml").read_text(encoding="utf-8")) \
            if (gen / f"{cond}__{u['model']}__{P.SUITE}__t{u['trial']:02d}.yaml").exists() else yaml.safe_load(
            (gen / f"D__{u['model']}__{P.SUITE}__t{u['trial']:02d}.yaml").read_text(encoding="utf-8"))
        mine = P.build_unit_config(u)
        for k in ("experiment", "output_dir"):
            stored.pop(k), mine.pop(k)
        for k in ("provider", "path", "n_gpu_layers"):
            stored["model"].pop(k, None)
        for k in ("provider", "hf_id", "dtype"):
            mine["model"].pop(k)
        if u["condition"] == "F2" or u["model"] == "qwen2.5-3b":
            pass
        assert mine == stored, u["id"]


# ---------------------------------------------------------------- sampler chain (llama.cpp order)
def test_chain_order_and_filters():
    x = np.log(np.array([0.5, 0.25, 0.12, 0.08, 0.03, 0.02]))
    out = llama_chain_logits(x, top_k=5, top_p=0.9, min_p=0.05, temperature=1.0)
    kept = np.flatnonzero(np.isfinite(out))
    # top_k 5 keeps tokens 0-4 (mass 0.98): cumulative .51 .77 .89 .97 -> top_p 0.9 is crossed by the 4th token, which is kept; min_p 0.05 keeps it too
    assert list(kept) == [0, 1, 2, 3]
    out2 = llama_chain_logits(x, top_k=0, top_p=1.0, min_p=0.2, temperature=1.0)
    assert list(np.flatnonzero(np.isfinite(out2))) == [0, 1, 2]   # p >= 0.2 * 0.5 = 0.1 keeps 0.5, 0.25 and 0.12
    out3 = llama_chain_logits(x, top_k=0, top_p=1.0, min_p=0.0, temperature=0.5)
    assert np.allclose(out3, x / 0.5)                       # temperature is applied last and only scales


def test_chain_min_keep_and_temperature_after_filters():
    x = np.array([5.0, 1.0, 0.0])
    out = llama_chain_logits(x, top_k=1, top_p=0.0001, min_p=0.99, temperature=0.7)
    assert list(np.flatnonzero(np.isfinite(out))) == [0]
    # filters see the UNscaled distribution: with a very low temperature top_p must not change what is kept
    a = llama_chain_logits(x, 40, 0.95, 0.05, 1.0)
    b = llama_chain_logits(x, 40, 0.95, 0.05, 0.1)
    assert np.array_equal(np.isfinite(a), np.isfinite(b))


def test_sample_is_seeded_and_rejects_nan():
    x = np.log(np.array([0.4, 0.3, 0.2, 0.1]))
    a = [sample(x, 40, 0.95, 0.05, 0.7, np.random.default_rng(3)) for _ in range(5)]
    assert a == [sample(x, 40, 0.95, 0.05, 0.7, np.random.default_rng(3)) for _ in range(5)]
    with pytest.raises(FloatingPointError):
        llama_chain_logits(np.array([0.0, np.nan]), 40, 0.95, 0.05, 0.7)


# ---------------------------------------------------------------- client logic with a fake backend
class FakeBackend:
    """Echoes a fixed JSON tool call for any prompt; records every call so settings can be asserted."""
    def __init__(self, reply_ids=None, hit_eos=True):
        self.calls, self._eos = [], {7, 8}
        self.reply = reply_ids if reply_ids is not None else [1, 2, 3, 7]
        self.hit = hit_eos
        self.text = {1: '{"name": "', 2: "tool", 3: '", "arguments": {}}'}

    def render(self, user_prompt, enable_thinking):
        self.calls.append(("render", enable_thinking))
        return "<chat>" + user_prompt

    def encode(self, text):
        return list(range(10))

    def generate_ids(self, ids, max_new_tokens, temperature, seed, top_k, top_p, min_p, repeat_penalty):
        self.calls.append(("gen", max_new_tokens, temperature, seed, top_k, top_p, min_p, repeat_penalty))
        return list(self.reply), self.hit

    def decode(self, ids):
        return "".join(self.text.get(i, "?") for i in ids)

    def eos_ids(self):
        return set(self._eos)

    def info(self):
        return {"engine": "fake"}


def cfg_model(**kw):
    return {**P.build_unit_config(P.units()[0])["model"], **kw}


def test_client_passes_the_studys_settings():
    b = FakeBackend()
    c = FullPrecClient(cfg_model(), b)
    out = c.generate("hi", {}, temperature=0.7, seed=1235)
    assert out == '{"name": "tool", "arguments": {}}' and c.last_truncated() is False
    assert b.calls[0] == ("render", None)                                   # thinking default: no enable_thinking kwarg
    assert b.calls[1] == ("gen", 256, 0.7, 1235, 40, 0.95, 0.05, 1.0)       # max_tokens, temperature, seed, top_k, top_p, min_p, repeat_penalty
    c2 = FullPrecClient(cfg_model(thinking="off"), FakeBackend())
    c2.generate("hi")
    assert c2._b.calls[0] == ("render", False)


def test_truncation_flag_and_guards():
    c = FullPrecClient(cfg_model(max_tokens=3), FakeBackend(reply_ids=[1, 2, 3], hit_eos=False))
    c.generate("x")
    assert c.last_truncated() is True
    c = FullPrecClient(cfg_model(), FakeBackend(reply_ids=[1, 2, 3, 7], hit_eos=True))
    c.generate("x")
    assert c.last_truncated() is False
    with pytest.raises(ValueError):
        c.generate("x", tools=[{"type": "function"}])
    with pytest.raises(ValueError):
        c.generate("x", response_schema={"type": "object"})
    with pytest.raises(RuntimeError):                                       # context budget as in the llama.cpp client
        FullPrecClient(cfg_model(n_ctx=100), FakeBackend()).generate("x")


# ---------------------------------------------------------------- the unchanged runner, driven by the client
def _unit(cond="D", model="qwen3-4b", t=0):
    return next(u for u in P.units() if u["condition"] == cond and u["model"] == model and u["trial"] == t)


def test_runner_end_to_end_with_fake_backend(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/bfcl_tasks.jsonl").write_text((ROOT / "data/bfcl_tasks.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    seen = []

    class B(FakeBackend):
        def generate_ids(self, *a):
            seen.append(a[3])
            return super().generate_ids(*a)

    u = _unit(t=1)
    rc = run_unit(u, tmp_path, backend_factory=lambda hf, dt: B(), task_limit=3)
    assert rc == 0
    st = json.loads((tmp_path / u["output_dir"] / "_status.json").read_text(encoding="utf-8"))
    assert st["completed"] is False and st["num_records"] == 9               # 3 tasks x 3 conditions; smoke runs are never 'completed'
    run_dir = tmp_path / st["run_dir"]
    raw = [json.loads(l) for l in open(run_dir / "raw_outputs.jsonl", encoding="utf-8")]
    parsed = [json.loads(l) for l in open(run_dir / "parsed_results.jsonl", encoding="utf-8")]
    assert {r["seed"] for r in raw} == {1235} and {r["temperature"] for r in raw} == {0.7} and set(seen) == {1235}
    assert all(r["truncated"] is False for r in raw)
    assert all(p["metrics"] is not None for p in parsed)
    man = json.loads((run_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert man["model_backend"]["provider"] == "fullprec_hf" and man["run_factors"]["F1_max_tokens"] == 256
    assert man["run_factors"]["F2_thinking"] == "default"


def test_prompts_are_the_ones_the_llama_cpp_runs_used(tmp_path):
    """The study's own runner builds the same 300 prompts (sha256) as the stored confirmation run."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data/bfcl_tasks.jsonl").write_text((ROOT / "data/bfcl_tasks.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    rc = run_unit(_unit(), tmp_path, backend_factory=lambda hf, dt: FakeBackend(), task_limit=100)
    assert rc == 0
    st = json.loads((tmp_path / _unit()["output_dir"] / "_status.json").read_text(encoding="utf-8"))
    raw = [json.loads(l) for l in open(tmp_path / st["run_dir"] / "raw_outputs.jsonl", encoding="utf-8")]
    assert len(raw) == 300
    for r in raw:
        assert r["prompt_sha256"] == REF["prompts"][f"{r['task_id']}|{r['condition']}"]["prompt_sha256"]


def test_resume_skips_finished_and_quarantines_partial(tmp_path):
    u = _unit(t=2)
    d = tmp_path / u["output_dir"]
    d.mkdir(parents=True)
    (d / "junk.txt").write_text("partial")
    assert not is_done(u, tmp_path)
    (tmp_path / "data").mkdir()
    (tmp_path / "data/bfcl_tasks.jsonl").write_text((ROOT / "data/bfcl_tasks.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    run_unit(u, tmp_path, backend_factory=lambda hf, dt: FakeBackend(), task_limit=1)
    assert list((tmp_path / P.RESULTS / "_failed_attempts").glob("*"))        # the partial folder was moved, not overwritten


# ---------------------------------------------------------------- torch glue (skipped without torch / transformers / cached tokenizer)
def test_torch_glue_with_a_tiny_random_model(tmp_path):
    torch = pytest.importorskip("torch")
    tf = pytest.importorskip("transformers")
    try:
        tok = tf.AutoTokenizer.from_pretrained("Qwen/Qwen3-4B")
    except Exception:
        pytest.skip("tokenizer not available offline")
    from scripts.exploratory.fullprec.hf_backend import TransformersBackend
    cfg = tf.Qwen2Config(vocab_size=151936, hidden_size=32, intermediate_size=64, num_hidden_layers=2, num_attention_heads=2,
                         num_key_value_heads=2, max_position_embeddings=512, eos_token_id=[151645, 151643])
    torch.manual_seed(0)
    model = tf.Qwen2ForCausalLM(cfg)
    model.generation_config.eos_token_id = [151645, 151643]
    model.save_pretrained(tmp_path / "tiny")
    tok.save_pretrained(tmp_path / "tiny")
    b = TransformersBackend(str(tmp_path / "tiny"), "float16", device="cpu")
    ids = b.encode(b.render("Say hi.", None))
    a1, e1 = b.generate_ids(ids, 12, 0.7, 5, 40, 0.95, 0.05, 1.0)
    a2, e2 = b.generate_ids(ids, 12, 0.7, 5, 40, 0.95, 0.05, 1.0)
    a3, _ = b.generate_ids(ids, 12, 0.7, 6, 40, 0.95, 0.05, 1.0)
    assert a1 == a2 and len(a1) <= 12                                       # same seed, same output
    g1, _ = b.generate_ids(ids, 12, 0.0, 1, 40, 0.95, 0.05, 1.0)
    g2, _ = b.generate_ids(ids, 12, 0.0, 99, 40, 0.95, 0.05, 1.0)
    assert g1 == g2                                                         # greedy ignores the seed
    c = FullPrecClient(cfg_model(max_tokens=12), b)
    assert isinstance(c.generate("Say hi.", temperature=0.7, seed=5), str) and c.last_truncated() in (True, False)


# ---------------------------------------------------------------- the decision rule and the analysis
from scripts.exploratory.fullprec import analyze_fullprec as A


@pytest.mark.parametrize("d,f2,verdict", [(-0.30, -0.01, "reproduces"), (-0.30, -0.30, "does not reproduce"), (-0.02, 0.10, "does not reproduce"),
                                          (-0.05, 0.0, "does not reproduce"),            # exactly -0.05 is not below -0.05
                                          (-0.0500001, -0.05, "reproduces"),              # D below, F2 exactly at the gate = not below
                                          (-0.30, -0.0500001, "does not reproduce"), (0.2, 0.2, "does not reproduce")])
def test_decision_rule(d, f2, verdict):
    assert A.decide(d, f2)["verdict"] == verdict


class FakeRun:
    def __init__(self, rate):
        k = round(100 * rate)
        self.keys = {(f"t{i:03d}", c, None, None, t): (1.0 if i < k else 0.0, None) for i in range(100) for c in ("schema_drift", "fault_reporting") for t in range(3)}
        self.parts = []

    def __len__(self):
        return len(self.keys)


class FakeSource:
    def __init__(self, rates):
        self.rates = rates

    def run(self, cond, model, trials):
        return FakeRun(self.rates[(cond, model)])


def test_summarize_reproduces_and_not():
    ok = A.summarize(FakeSource({("D", P.OLD): 0.8, ("D", P.NEW): 0.5, ("F2", P.NEW): 0.8}), 3)
    assert ok["verdict"] == "reproduces" and ok["D"]["diff"] == pytest.approx(-0.3)
    bad = A.summarize(FakeSource({("D", P.OLD): 0.8, ("D", P.NEW): 0.5, ("F2", P.NEW): 0.5}), 3)
    assert bad["verdict"] == "does not reproduce" and "F2 is also below" in bad["why"]
    none = A.summarize(FakeSource({("D", P.OLD): 0.8, ("D", P.NEW): 0.79, ("F2", P.NEW): 0.8}), 3)
    assert none["verdict"] == "does not reproduce" and "no flip under D" in none["why"]
    assert "reproduces" in A.render({"fullprec": ok, "reference_llama_cpp_trials_0_2": ok, "reference_llama_cpp_trials_0_9": None,
                                     "prompt_hash_match_with_llama_cpp_runs": {"checked": 0, "mismatch": None}})


def test_analysis_reads_real_run_folders(tmp_path):
    """All 9 units run with a fake backend into a temp root, then read back by the analysis (merge, prompts, truncation)."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data/bfcl_tasks.jsonl").write_text((ROOT / "data/bfcl_tasks.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    import scripts.exploratory.fullprec.run_lane as RL
    for u in P.units():                                                       # full 100 tasks are needed for 'completed'
        rc = RL.run_unit({**u}, tmp_path, backend_factory=lambda hf, dt: FakeBackend(hit_eos=False, reply_ids=[1, 2, 3]), task_limit=None)
        assert rc == 0, u["id"]
    src = A.Source(tmp_path / P.RESULTS, "fullprec")
    s = A.summarize(src, 3)
    assert s["verdict"] == "does not reproduce" and s["D"]["diff"] == 0.0
    assert s["truncation_D"][P.NEW]["all_conditions"]["records"] == 900 and s["truncation_D"][P.NEW]["all_conditions"]["rate"] in (0.0, 1.0)


# ---------------------------------------------------------------- archive and import
def _run_all_fake(root):
    import scripts.exploratory.fullprec.run_lane as RL
    (root / "data").mkdir(exist_ok=True)
    (root / "data/bfcl_tasks.jsonl").write_text((ROOT / "data/bfcl_tasks.jsonl").read_text(encoding="utf-8"), encoding="utf-8")
    for u in P.units():
        assert RL.run_unit(u, root, backend_factory=lambda hf, dt: FakeBackend(), task_limit=None) == 0


def test_archive_is_self_contained(tmp_path):
    import subprocess
    import sys
    import zipfile
    from scripts.exploratory.fullprec import make_archive as MA
    fs = [f.relative_to(ROOT).as_posix() for f in MA.files()]
    assert "data/bfcl_tasks.jsonl" in fs and "scripts/exploratory/fullprec/references.json" in fs
    assert not any(f.startswith(("results", "models", ".venv", "analysis")) or "__pycache__" in f or f.endswith((".env", ".key")) for f in fs)
    z = tmp_path / "a.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in fs:
            zf.write(ROOT / f, f)
    ex = tmp_path / "x"
    zipfile.ZipFile(z).extractall(ex)
    code = "import scripts.exploratory.fullprec.run_lane, scripts.exploratory.fullprec.check_templates, scripts.exploratory.fullprec.client; print('ok')"
    r = subprocess.run([sys.executable, "-c", code], cwd=ex, capture_output=True, text=True, env={"PYTHONPATH": str(ex), "SYSTEMROOT": "C:/Windows", "PATH": ""})
    assert r.stdout.strip() == "ok", r.stderr[-500:]


def test_export_import_roundtrip(tmp_path):
    import hashlib
    import shutil
    import zipfile
    from scripts.exploratory.fullprec import import_results as IR
    work = tmp_path / "w"
    work.mkdir()
    _run_all_fake(work)
    exp = tmp_path / "exp"
    shutil.copytree(work / P.RESULTS, exp / "results_exploratory" / "fullprec")
    (exp / "SHA256SUMS").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(exp).as_posix()}\n"
                                            for p in sorted(exp.rglob("*")) if p.is_file() and p.name != "SHA256SUMS"), encoding="utf-8")
    z = tmp_path / "r.zip"
    shutil.make_archive(str(z.with_suffix("")), "zip", exp)
    dest = tmp_path / "laptop"
    dest.mkdir()
    assert IR.main([str(z), "--dest", str(dest)]) == 0                       # dry run passes, copies nothing
    assert not (dest / P.RESULTS).exists()
    assert IR.main([str(z), "--dest", str(dest), "--apply"]) == 0
    assert len(list((dest / P.RESULTS).glob("*/*/*/t*/_status.json"))) == 9
    assert IR.main([str(z), "--dest", str(dest), "--apply"]) == 1            # never overwrites units that are already present
    # a corrupted file is caught
    bad = next(p for p in exp.rglob("raw_outputs.jsonl"))
    bad.write_text(bad.read_text(encoding="utf-8") + " ", encoding="utf-8")
    z2 = tmp_path / "r2.zip"
    shutil.make_archive(str(z2.with_suffix("")), "zip", exp)
    assert IR.main([str(z2), "--dest", str(tmp_path / "l2")]) == 1


def test_notebook_is_valid_and_points_at_the_plan():
    nb = json.loads((ROOT / "kaggle/exploratory/fullprec.ipynb").read_text(encoding="utf-8"))
    import ast
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            ast.parse("".join(c["source"]))
    text = "".join("".join(c["source"]) for c in nb["cells"])
    assert "FULLPREC_PLAN.md" in text and "check_templates" in text and "fullprec_results.zip" in text
