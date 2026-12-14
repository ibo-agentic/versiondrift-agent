"""Confirmation round (PLAN_CONFIRM.md): plan, configs, runner safety, Prediction 1 and 2 code, notebook.

The Prediction 1 code is validated on the main study's existing qwen25 -> qwen3 records (D, F1, F2) and tested on fake data for every
interpretation band, the "not run" case and a missing F2."""
import json
from pathlib import Path

import pytest

from scripts.confirm import plan_confirm as P
from scripts.confirm.analyze_confirm import MainStudySource, band, gate_cfg, prediction1, prediction2, _pair_boot

ROOT = Path(__file__).resolve().parents[1]
HAS_MAIN = (ROOT / "results_v3" / "D" / "qwen3").exists() and (ROOT / "results_v2" / "D" / "qwen3").exists()


# ---------------------------------------------------------------- fake data
class FakeRun:
    def __init__(self, rate: float):
        """100 tasks x 2 stress conditions x 10 trials; the first round(100 * rate) tasks pass."""
        k = round(100 * rate)
        self.keys = {(f"t{i:03d}", c, None, None, t): (1.0 if i < k else 0.0, None if i < k else "semantic")
                     for i in range(100) for c in ("schema_drift", "fault_reporting") for t in range(10)}

    def __len__(self):
        return len(self.keys)


class FakeSource:
    def __init__(self, runs: dict):
        self.runs = runs

    def run(self, cond, model, suite):
        return self.runs.get((cond, model, suite))

    def run_dirs(self, cond, model, suite):
        return []


def thinking_world(pattern_pairs: int, suites_with_pattern=3):
    """The 4 thinking pairs; the first `pattern_pairs` show the D-harmful / F1, F2-not-harmful pattern in `suites_with_pattern`
    suites; the others are neutral everywhere."""
    runs = {}
    for i, (name, old, new, _, _) in enumerate(P.THINKING_PAIRS):
        for si, s in enumerate(P.SUITES):
            show = i < pattern_pairs and si < suites_with_pattern
            for cond in ("D", "F1", "D_RERUN"):
                runs[(cond, old, s)] = FakeRun(0.8)
            runs[("D", new, s)] = FakeRun(0.5 if show else 0.8)          # diff -0.30 -> harmful
            runs[("F1", new, s)] = FakeRun(0.8)                           # neutral
            runs[("F2", new, s)] = FakeRun(0.85)                          # neutral
            runs[("D_RERUN", new, s)] = FakeRun(0.5 if show else 0.8)
    return runs


@pytest.fixture(scope="module")
def cfg():
    return gate_cfg()


@pytest.mark.parametrize("k, expect", [(4, "supported"), (3, "supported"), (2, "partly supported"), (1, "not supported"), (0, "not supported")])
def test_interpretation_bands(cfg, k, expect):
    p1 = prediction1(FakeSource(thinking_world(k)), cfg)
    assert p1["n_show"] == k and p1["band"] == expect
    assert all(p["status"] == "run" for p in p1["pairs"])


def test_band_function():
    assert [band(n) for n in range(5)] == ["not supported", "not supported", "partly supported", "supported", "supported"]


def test_two_of_three_suites_needed(cfg):
    p1 = prediction1(FakeSource(thinking_world(4, suites_with_pattern=1)), cfg)
    assert p1["n_show"] == 0
    p1 = prediction1(FakeSource(thinking_world(4, suites_with_pattern=2)), cfg)
    assert p1["n_show"] == 4


def test_not_run_pair_is_reported_and_counts_as_not_showing(cfg):
    runs = thinking_world(4)
    name, old, new, _, _ = P.THINKING_PAIRS[0]
    del runs[("D_RERUN", new, "bfcl_simple")]                      # one missing run -> the pair is not fully finished
    p1 = prediction1(FakeSource(runs), cfg)
    assert p1["pairs"][0]["status"] == "not run" and not p1["pairs"][0]["shows_pattern"]
    assert p1["not_run"] == [name] and p1["n_show"] == 3 and p1["band"] == "supported"


QWEN = ("qwen2.5-3b->qwen3-4b", "qwen2.5-1.5b->qwen3-1.7b")
NON_QWEN = ("smollm2-1.7b->smollm3-3b", "minicpm4-8b->minicpm4.1-8b")


def named_world(showing, not_run=()):
    """The 4 thinking pairs by name: pairs in `showing` show the pattern in all 3 suites; pairs in `not_run` miss one F2 run."""
    runs = {}
    for name, old, new, _, _ in P.THINKING_PAIRS:
        show = name in showing
        for s in P.SUITES:
            for cond in ("D", "F1", "D_RERUN"):
                runs[(cond, old, s)] = FakeRun(0.8)
            runs[("D", new, s)] = runs[("D_RERUN", new, s)] = FakeRun(0.5 if show else 0.8)
            runs[("F1", new, s)] = FakeRun(0.8)
            runs[("F2", new, s)] = FakeRun(0.85)
        if name in not_run:
            del runs[("F2", new, "bfcl_simple")]
    return runs


def test_family_groups_are_the_four_thinking_pairs():
    from scripts.confirm.analyze_confirm import NON_QWEN_PAIRS, QWEN_PAIRS
    assert QWEN_PAIRS == QWEN and NON_QWEN_PAIRS == NON_QWEN
    assert set(QWEN) | set(NON_QWEN) == {p[0] for p in P.THINKING_PAIRS}


@pytest.mark.parametrize("showing, not_run, n_nq, beyond, all_fam, band_expect", [
    (QWEN + NON_QWEN, (), 2, True, True, "supported"),                       # both non-Qwen pairs yes
    (QWEN + NON_QWEN[:1], (), 1, True, False, "supported"),                  # one non-Qwen pair yes
    (QWEN, (), 0, False, False, "partly supported"),                         # no non-Qwen pair
    (QWEN + NON_QWEN, NON_QWEN[1:], 1, True, False, "supported"),            # one non-Qwen pair shows it but is not run
])
def test_family_level_statement(cfg, showing, not_run, n_nq, beyond, all_fam, band_expect):
    from scripts.confirm.analyze_confirm import fmt_family, public_p1
    p1 = prediction1(FakeSource(named_world(showing, not_run)), cfg)
    f = p1["family"]
    assert f["qwen"]["n_show"] == 2 and f["non_qwen"]["n_show"] == n_nq
    assert f["extends_beyond_qwen"] is beyond and f["holds_across_all_families"] is all_fam
    assert p1["band"] == band_expect                                          # the bands are unchanged by the family statement
    assert f["statement"] == ("the pattern holds across all tested families" if all_fam else
                              "the pattern extends beyond Qwen (not across all tested families)" if beyond else
                              "the pattern is not shown to extend beyond Qwen")
    for n in not_run:
        assert f["non_qwen"]["pairs"][n] == "not run" and f["non_qwen"]["not_run"] == [n]
    assert public_p1(p1)["family"] == f and f["statement"] in fmt_family(f)


def test_family_all_families_needs_a_qwen_pair(cfg):
    f = prediction1(FakeSource(named_world(NON_QWEN)), cfg)["family"]
    assert f["non_qwen"]["n_show"] == 2 and f["qwen"]["n_show"] == 0
    assert f["extends_beyond_qwen"] and not f["holds_across_all_families"]


def test_family_is_none_outside_the_four_plan_pairs(cfg):
    p1 = prediction1(FakeSource(thinking_world(4)), cfg, pairs=P.THINKING_PAIRS[:2])
    assert p1["family"] is None


def test_not_run_pair_is_never_partly_reported(cfg):
    from scripts.confirm.analyze_confirm import fmt_p1, public_p1
    runs = thinking_world(4)
    name, old, new, _, _ = P.THINKING_PAIRS[0]
    del runs[("F1", new, "bfcl_multiple")]                          # the pair's synthetic and bfcl_simple suites are complete
    p1 = prediction1(FakeSource(runs), cfg)
    pub = public_p1(p1)["pairs"][0]
    assert pub == {"pair": name, "status": "not run", "shows_pattern": False}      # no verdicts, no suite count
    rows = [l for l in fmt_p1(p1) if l.startswith(f"| {name} ") or l.startswith(f"| **{name}**")]
    assert len(rows) == 1 and "not run" in rows[0] and "harmful" not in rows[0] and "-0." not in rows[0]
    assert all(p["status"] == "run" for p in public_p1(p1)["pairs"][1:]) and "suites" in public_p1(p1)["pairs"][1]


def test_prediction2_not_run_pair_contributes_no_partial_decisions(cfg):
    runs = {}
    for name, old, new, _, _ in P.NONTHINKING_PAIRS:
        for s in P.SUITES:
            for cond in ("D", "F1", "D_RERUN"):
                runs[(cond, old, s)] = FakeRun(0.8)
                runs[(cond, new, s)] = FakeRun(0.8)
    first = P.NONTHINKING_PAIRS[0]
    del runs[("D_RERUN", first[2], "bfcl_multiple")]                # its first two suites are complete
    p2 = prediction2(FakeSource(runs), cfg)
    assert p2["not_run"] == [first[0]] and all(r["pair"] != first[0] for r in p2["decisions"])
    assert p2["round"]["decisions"] == 12 and p2["round"]["pairs"] == 4


def test_missing_f2_means_not_run_and_no_pattern(cfg):
    runs = thinking_world(4)
    name, old, new, _, _ = P.THINKING_PAIRS[1]
    del runs[("F2", new, "synthetic")]
    p1 = prediction1(FakeSource(runs), cfg)
    pr = p1["pairs"][1]
    assert pr["suites"]["synthetic"]["F2_missing"] and not pr["suites"]["synthetic"]["pattern"]
    assert pr["status"] == "not run" and not pr["shows_pattern"]


def test_f1_or_f2_harmful_breaks_the_pattern(cfg):
    runs = thinking_world(4)
    _, old, new, _, _ = P.THINKING_PAIRS[2]
    for s in P.SUITES:
        runs[("F2", new, s)] = FakeRun(0.5)                         # F2 harmful too -> not the pattern
    p1 = prediction1(FakeSource(runs), cfg)
    assert not p1["pairs"][2]["shows_pattern"] and p1["n_show"] == 3


@pytest.mark.skipif(not HAS_MAIN, reason="main-study records not present")
def test_validation_on_main_study_qwen25_qwen3(cfg):
    import csv
    p1 = prediction1(MainStudySource(), cfg, pairs=[("qwen25->qwen3", "qwen25", "qwen3", "thinking", "laptop")], check_complete=False)
    rows = {(r["protocol"], r["suite"]): r for r in csv.DictReader(open(ROOT / "analysis_out_v3_p7" / "decisions_all_protocols.csv"))
            if r["pair"] == "qwen25->qwen3"}
    pr = p1["pairs"][0]
    for s in P.SUITES:
        v = pr["suites"][s]
        assert v["D"]["label"] == "harmful" and v["F1"]["label"] != "harmful" and v["F2"]["label"] != "harmful"
        for c in ("D", "F1", "F2"):
            assert v[c]["label"] == rows[(c, s)]["label_point"]
            assert v[c]["diff"] == pytest.approx(float(rows[(c, s)]["stress_diff"]), abs=1e-9)
        assert v["pattern"] and v["mechanism_consistent"]
    assert pr["shows_pattern"]


def test_prediction2_and_pooling(cfg):
    runs = {}
    for name, old, new, _, _ in P.NONTHINKING_PAIRS:
        for s in P.SUITES:
            for cond in ("D", "F1", "D_RERUN"):
                runs[(cond, old, s)] = FakeRun(0.8)
            runs[("D", new, s)] = FakeRun(0.86)                      # beneficial
            runs[("F1", new, s)] = FakeRun(0.84 if name.startswith("olmo") else 0.86)   # olmo: F1 neutral -> 3 F1 flips
            runs[("D_RERUN", new, s)] = FakeRun(0.86)
    p2 = prediction2(FakeSource(runs), cfg)
    assert p2["round"]["decisions"] == 15 and p2["round"]["pairs"] == 5
    assert p2["round"]["f1_flip_rate"] == pytest.approx(3 / 15) and p2["round"]["rerun_flip_rate"] == 0
    assert p2["round"]["ci95"][0] <= p2["round"]["excess"] <= p2["round"]["ci95"][1]


def test_pair_bootstrap_pools_all_decisions():
    r = _pair_boot({"a": [(1, 0)] * 3, "b": [(0, 0)] * 3, "c": [(0, 1)] * 3}, B=500)
    assert r["decisions"] == 9 and r["excess"] == pytest.approx(0.0)


# ---------------------------------------------------------------- plan and configs
def test_pairs_models_and_sha_match_the_load_tests():
    rec = json.loads((ROOT / "analysis" / "exploratory" / "FEASIBILITY_load_tests.json").read_text(encoding="utf-8"))
    assert len(P.PAIRS) == 9 and len(P.THINKING_PAIRS) == 4 and len(P.NONTHINKING_PAIRS) == 5
    for m, (repo, fname, sha, size, local, think) in P.MODELS.items():
        d = rec[m]["download"]
        assert (repo, fname, sha, size) == (d["repo"], d["file"], d["sha256"], d["bytes"])
    for _, old, new, kind, _ in P.PAIRS:
        assert P.MODELS[new][5] == (kind == "thinking") and not P.MODELS[old][5]


def test_unit_counts_and_order():
    lap, kag = P.units("laptop"), P.units("kaggle")
    assert len(kag) == 2 * 3 * 10 * 3 + 3 * 10                     # minicpm4: D, F1, rerun; minicpm4.1: + F2
    assert P.machine_models("laptop")[:2] == ["qwen2.5-3b", "qwen3-4b"] and P.machine_models("laptop")[-1] == "falcon-h1-3b"
    assert len({u["id"] for u in lap + kag}) == len(lap) + len(kag)
    for m in P.MODELS:
        machines = {u["machine"] for u in lap + kag if u["model"] == m}
        assert len(machines) == 1                                  # a model (and so both models of a pair) runs on one machine


def test_disk_plan_downloads_each_model_once():
    plan = P.disk_plan("laptop")
    downloads = [m for s, m in plan if s == "download"]
    assert len(downloads) == len(set(downloads)) == len(P.machine_models("laptop"))
    order = P.units("laptop")
    for s, m in plan:
        if s == "delete":
            last = max(i for i, u in enumerate(order) if u["model"] == m)
            assert all(order[j]["model"] != m for j in range(last + 1, len(order)))


def test_unit_config_equals_the_main_study_config_outside_trial_keys():
    from scripts.real_run_one import build_config
    for cond in ("D", "F1", "F2", "D_RERUN"):
        u = next(x for x in P.units("laptop") if x["condition"] == cond and x["trial"] == 3)
        c = P.build_unit_config(u)
        ref = build_config(u["model"], u["gguf"], u["suite"], u["data"], protocol=P.CONDITIONS[cond][0], output_dir=u["output_dir"])
        diff = {k for k in set(c) | set(ref) if c.get(k) != ref.get(k)}
        assert diff <= {"experiment", "trials", "trial_seeds", "trial_temperatures"}, diff
        assert c["trial_seeds"] == [P.CONDITIONS[cond][1] + 3] and c["trial_temperatures"] == [0.7] and c["seed"] == 1234
        assert c["model"]["max_tokens"] == (1024 if cond == "F1" else 256)
        assert c["model"]["thinking"] == ("off" if cond == "F2" else "default")


def test_greedy_first_trial_and_deadline():
    assert P.trial_temps() == [0.0] + [0.7] * 9
    assert P.PLAN_DEADLINE_UTC.isoformat() == "2026-12-10T18:29:00+00:00"      # the tagged plan's date, unchanged
    assert P.DEADLINE_UTC.isoformat() == "2026-12-16T18:29:00+00:00"           # logged override, DEVIATIONS.md 2026-12-09 and 2026-12-11
    assert P.DEADLINE_LABEL == "2026-12-16 23:59 IST"
    o = json.loads(P.DEADLINE_OVERRIDE.read_text(encoding="utf-8"))
    assert o["original_deadline_local"] == "2026-12-10 23:59 IST" and o["previous_override"] == "2026-12-13 23:59 IST"
    assert o["extended_again"] is True and o["decided"] == "2026-12-11"


def test_deadline_override_rules(tmp_path):
    assert P.effective_deadline(tmp_path / "none.json") == (P.PLAN_DEADLINE_UTC, P.PLAN_DEADLINE_LABEL)
    for bad in ("2026-12-10T18:29:00+00:00", "2026-12-09T18:29:00+00:00", "2026-12-13T18:29:00"):
        f = tmp_path / "o.json"
        f.write_text(json.dumps({"deadline_utc": bad, "deadline_local": "x"}), encoding="utf-8")
        with pytest.raises(ValueError, match="later than the plan"):
            P.effective_deadline(f)


def test_not_run_rule_does_not_read_a_date():
    src = (ROOT / "scripts" / "confirm" / "analyze_confirm.py").read_text(encoding="utf-8")
    assert "DEADLINE" not in src and "datetime" not in src      # 'not run' = incomplete runs only, whatever the stop date


def test_run_config_file_matches_the_plan():
    assert json.loads((ROOT / "configs" / "confirm" / "run_config.json").read_text(encoding="utf-8")) == json.loads(json.dumps(P.run_config_doc()))


# ---------------------------------------------------------------- runner safety
def test_second_runner_is_refused(tmp_path):
    from scripts.confirm.run_confirm import Lock
    with Lock(tmp_path):
        with pytest.raises(SystemExit, match="only one runner"):
            with Lock(tmp_path):
                pass


def test_runner_starts_nothing_after_the_deadline(tmp_path, monkeypatch):
    from datetime import timedelta
    from scripts.confirm import run_confirm as RC
    monkeypatch.setattr(RC, "now", lambda: P.DEADLINE_UTC + timedelta(seconds=1))
    called = []
    monkeypatch.setattr(RC.subprocess, "run", lambda *a, **k: called.append(a))
    monkeypatch.setattr(RC.fetch, "verified", lambda *a, **k: True)
    (tmp_path / "DEVIATIONS.md").write_text("# x\n")
    assert RC.main([], root=tmp_path) == 0
    assert not called
    assert "deadline" in (tmp_path / "results_confirm" / "events.jsonl").read_text()
    assert "Confirmation round (plan-confirm-v1): run events" in (tmp_path / "DEVIATIONS.md").read_text()


def test_import_refuses_a_checksum_mismatch(tmp_path):
    from scripts.confirm.import_kaggle import verify
    u = P.units("kaggle")[0]
    d = tmp_path / "exp" / u["output_dir"]
    d.mkdir(parents=True)
    (d / "_status.json").write_text(json.dumps({"plan": P.PLAN_ID, "completed": True, "num_records": 300}))
    (tmp_path / "exp" / f"SHA256SUMS_{u['model']}.txt").write_text(f"{'0' * 64}  {u['output_dir']}/_status.json\n")
    ok, problems = verify(tmp_path / "exp")
    assert problems and "checksum mismatch" in problems[0]


def test_notebook_builds_and_uses_the_plan_modules():
    import subprocess
    import sys
    subprocess.run([sys.executable, str(ROOT / "kaggle" / "confirm" / "make_confirm_notebook.py")], check=True, capture_output=True)
    nb = json.loads((ROOT / "kaggle" / "confirm" / "confirm_runner.ipynb").read_text(encoding="utf-8"))
    src = "\n".join("".join(c["source"]) for c in nb["cells"])
    for needle in ("scripts.confirm.kaggle_lane", "scripts.confirm.import_kaggle", "kaggle_install", "EXPECTED_PLAN = \"plan-confirm-v1\"",
                   "SESSION_BUDGET_HOURS = 11.0", "2 x Tesla T4"):
        assert needle in src, needle


# ---- download step (DEVIATIONS 2026-12-02): retry with resume, pre-placed file, wrong file refused ----
def _fake_model(monkeypatch, tmp_path, data=b"x" * 1000):
    import hashlib
    from scripts.confirm import fetch as F
    repo, fname, _, _, local, think = P.MODELS["qwen2.5-3b"]
    monkeypatch.setitem(P.MODELS, "qwen2.5-3b", (repo, fname, hashlib.sha256(data).hexdigest(), len(data), local, think))
    monkeypatch.setattr(F, "_sleep", lambda s: None)
    return F, tmp_path / local, data


def test_download_retries_and_resumes_the_partial_file(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    part = dst.with_suffix(dst.suffix + ".part")
    calls = []

    def flaky(url, p):                           # each attempt appends 300 bytes (curl -C -), then the connection is reset
        calls.append(p.stat().st_size if p.exists() else 0)
        with open(p, "ab") as fh:
            fh.write(data[len(calls) * 0 + (p.stat().st_size if p.exists() else 0):][:300])
        return 56 if p.stat().st_size < len(data) else 0
    monkeypatch.setattr(F, "_curl", flaky)
    logs = []
    out = F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: logs.append((k, m)))
    assert out == dst and dst.read_bytes() == data and not part.exists()
    assert calls == [0, 300, 600, 900]                       # every retry continued from where the last one stopped
    assert [k for k, _ in logs] == ["download_retry"] * 3 and "waiting 15 s" in logs[0][1]


def test_download_waits_grow_and_it_gives_up_without_progress(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    waits, t = [], [0.0]
    monkeypatch.setattr(F, "_sleep", lambda s: (waits.append(s), t.__setitem__(0, t[0] + s)))
    monkeypatch.setattr(F, "_clock", lambda: t[0])
    monkeypatch.setattr(F, "_curl", lambda url, p: 56)
    with pytest.raises(F.FetchError, match="no progress"):
        F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: None)
    assert waits[:6] == [15, 30, 60, 120, 240, 480] and max(waits) == 600
    assert 6000 < sum(waits) <= 7200                         # about 2 hours


def test_progress_resets_the_waits(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    waits, n = [], [0]
    monkeypatch.setattr(F, "_sleep", lambda s: waits.append(s))

    def grow(url, p):
        n[0] += 1
        with open(p, "ab") as fh:
            fh.write(data[(p.stat().st_size if p.exists() else 0):][:100])
        return 56 if p.stat().st_size < len(data) else 0
    monkeypatch.setattr(F, "_curl", grow)
    F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: None)
    assert set(waits) == {15}                                # progress every time: the wait never grows


def test_a_correct_preplaced_file_is_used_without_downloading(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    dst.parent.mkdir(parents=True)
    dst.write_bytes(data)
    monkeypatch.setattr(F, "_curl", lambda *a: pytest.fail("must not download"))
    logs = []
    assert F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: logs.append(k)) == dst and logs == ["preplaced"]


def test_a_correct_file_in_the_flat_models_folder_is_moved_into_place(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    flat = tmp_path / "models" / P.MODELS["qwen2.5-3b"][1]
    flat.parent.mkdir(parents=True, exist_ok=True)
    flat.write_bytes(data)
    monkeypatch.setattr(F, "_curl", lambda *a: pytest.fail("must not download"))
    assert F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: None) == dst and dst.read_bytes() == data and not flat.exists()


def test_a_wrong_preplaced_file_is_refused_and_deleted(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    dst.parent.mkdir(parents=True)
    dst.write_bytes(b"y" * len(data))                       # right size, wrong content
    assert not F.verified("qwen2.5-3b", tmp_path)
    monkeypatch.setattr(F, "_curl", lambda *a: 56)
    monkeypatch.setattr(F, "GIVE_UP_S", 0)
    logs = []
    with pytest.raises(F.FetchError):
        F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: logs.append(k))
    assert logs[0] == "wrong_file" and not dst.exists()


def test_a_download_with_the_wrong_checksum_is_deleted(monkeypatch, tmp_path):
    F, dst, data = _fake_model(monkeypatch, tmp_path)
    monkeypatch.setattr(F, "_curl", lambda url, p: (p.write_bytes(b"z" * len(data)), 0)[1])
    with pytest.raises(F.FetchError, match="does not match"):
        F.fetch("qwen2.5-3b", tmp_path, log=lambda k, m: None)
    assert not dst.exists()


def test_download_list_has_every_laptop_model(capsys):
    from scripts.confirm import fetch as F
    assert F.main([]) == 0
    out = capsys.readouterr().out
    for m in P.machine_models("laptop"):
        repo, fname, sha, size, local, _ = P.MODELS[m]
        assert f"https://huggingface.co/{repo}/resolve/main/{fname}" in out and sha in out and str(size) in out
    assert "minicpm" not in out


# ---------------------------------------------------------------- laptop queue order override (DEVIATIONS.md, 2026-12-09)
def test_laptop_queue_runs_thinking_pair_models_first_and_keeps_inner_order():
    planned = P.units("laptop", planned=True)
    now = P.units("laptop")
    assert [u["id"] for u in sorted(planned, key=lambda u: u["id"])] == [u["id"] for u in sorted(now, key=lambda u: u["id"])]
    think_models = {m for _, o, w, k, mach in P.PAIRS if k == "thinking" and mach == "laptop" for m in (o, w)}
    models_now = P.machine_models("laptop")
    first_non = min(i for i, m in enumerate(models_now) if m not in think_models)
    assert all(m in think_models for m in models_now[:first_non]) and set(models_now[:first_non]) == think_models
    assert not any(m in think_models for m in models_now[first_non:])
    for m in P.machine_models("laptop", planned=True):          # order inside each model is the plan's
        assert [u["id"] for u in now if u["model"] == m] == [u["id"] for u in planned if u["model"] == m]
    assert [m for m in P.machine_models("laptop") if m in think_models] == \
        [m for m in P.machine_models("laptop", planned=True) if m in think_models]
    assert P.machine_models("kaggle") == P.machine_models("kaggle", planned=True)


def test_queue_override_must_list_exactly_the_laptop_models(tmp_path, monkeypatch):
    bad = tmp_path / "q.json"
    bad.write_text(json.dumps({"model_order": ["qwen2.5-3b"]}), encoding="utf-8")
    monkeypatch.setattr(P, "QUEUE_OVERRIDE", bad)
    with pytest.raises(ValueError, match="exactly the laptop models"):
        P.machine_models("laptop")
    assert P.machine_models("laptop", planned=True)[:2] == ["qwen2.5-3b", "qwen3-4b"]    # planned order ignores the file

