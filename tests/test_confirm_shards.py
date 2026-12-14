"""Sharding of the MiniCPM pair on Kaggle (DEVIATIONS.md 2026-12-14): coverage, identical units, lane runner, multi-shard import."""
from __future__ import annotations

import json
import sys
import types
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.confirm import import_kaggle as IK  # noqa: E402
from scripts.confirm import kaggle_lane as KL  # noqa: E402
from scripts.confirm import plan_confirm as P  # noqa: E402
from scripts.confirm import shards as SH  # noqa: E402
from scripts.confirm.run_unit import is_done  # noqa: E402

ALL = P.units("kaggle")
BY_ID = {u["id"]: u for u in ALL}
N = SH.DEFAULT_SHARDS            # 8 shards: 4 accounts x 2 concurrent sessions (DEVIATIONS.md 2026-12-14)


# ---------------------------------------------------------------- the split
@pytest.mark.parametrize("n", [1, 2, 3, 5, 7, 8])
def test_shards_cover_all_210_units_exactly_once(n):
    ls = SH.lanes(n)
    assert len(ls) == 2 * n
    ids = [u["id"] for lane in ls for u in lane]
    assert len(ALL) == 210 and len(ids) == 210 and len(set(ids)) == 210       # no unit twice, none missing
    assert set(ids) == set(BY_ID)
    for k in range(1, n + 1):                                                  # shard = its two lanes; no unit in two shards
        assert {u["id"] for u in SH.shard_units(n, k)} == {u["id"] for g in (0, 1) for u in SH.lane_units(n, k, g)}
    seen = set()
    for k in range(1, n + 1):
        s = {u["id"] for u in SH.shard_units(n, k)}
        assert not (s & seen)
        seen |= s
    assert seen == set(BY_ID)


def test_sharded_units_are_byte_identical_to_the_unsharded_ones():
    for lane in SH.lanes(N):
        for u in lane:
            assert json.dumps(u, sort_keys=True) == json.dumps(BY_ID[u["id"]], sort_keys=True)
            assert u == P.unit(u["model"], u["condition"], u["suite"], u["trial"], "kaggle")      # rebuilt from the plan code
    for lane in SH.lanes(N):                                                   # the run configs come from the same plan code
        u = lane[0]
        assert json.dumps(P.build_unit_config(u), sort_keys=True) == json.dumps(P.build_unit_config(BY_ID[u["id"]]), sort_keys=True)


def test_every_unit_is_a_minicpm_unit_on_the_kaggle_machine():
    assert {u["model"] for u in ALL} == {"minicpm4-8b", "minicpm4.1-8b"}
    assert {u["machine"] for u in ALL} == {"kaggle"}
    assert sum(u["model"] == "minicpm4-8b" for u in ALL) == 90 and sum(u["model"] == "minicpm4.1-8b" for u in ALL) == 120


def test_split_is_deterministic_balanced_and_in_plan_order():
    assert [[u["id"] for u in lane] for lane in SH.lanes(N)] == [[u["id"] for u in lane] for lane in SH.lanes(N)]
    loads = [sum(SH.weight(u) for u in lane) for lane in SH.lanes(N)]
    assert max(loads) - min(loads) <= max(SH.WEIGHT_MIN.values())              # LPT bound: lanes differ by less than one heavy unit
    pos = {u["id"]: i for i, u in enumerate(ALL)}
    for lane in SH.lanes(N):
        assert [pos[u["id"]] for u in lane] == sorted(pos[u["id"]] for u in lane)
    rows = SH.report(N)
    assert len(rows) == N and all(r["thinking_units"] > 0 for r in rows)
    assert max(r["wall_hours"] for r in rows) - min(r["wall_hours"] for r in rows) < 0.5


def test_eight_shards_four_accounts_two_sessions_each():
    assert N == 8 and SH.GPUS_PER_SHARD == 2
    accounts = [(1, 2), (3, 4), (5, 6), (7, 8)]                                     # person 1: shards 1+2 ... person 4: shards 7+8
    covered = []
    for pair in accounts:
        mine = [u["id"] for k in pair for u in SH.shard_units(N, k)]
        assert len(set(mine)) == len(mine)
        covered += mine
    assert len(covered) == 210 and set(covered) == set(BY_ID)                       # the four accounts together cover every unit once
    assert sum(len(SH.shard_units(N, k)) for k in range(1, N + 1)) == 210           # unit counts differ (cheap units are many); hours are equal
    hours = [sum(SH.weight(u) for u in SH.shard_units(N, k)) / 60 for k in range(1, N + 1)]
    assert max(hours) - min(hours) < 0.05 * max(hours)                              # shards within 5% of each other in planned hours


def test_each_eight_shard_session_fits_in_the_session_budget():
    rows = SH.report(N)
    for r in rows:                                                                   # planning estimate, also with +25% on everything
        assert r["wall_hours"] <= 8.0, r
        assert r["wall_hours"] * 1.25 <= SH.SESSION_BUDGET_H, r
    assert abs(sum(r["gpu_hours"] for r in rows) - 117.1) < 1.0
    assert max(r["wall_hours"] for r in rows) - min(r["wall_hours"] for r in rows) < 0.5


def test_shard_arguments_are_checked():
    for bad in ((N, 0, 0), (N, N + 1, 0), (N, 1, 2), (0, 1, 0)):
        with pytest.raises(ValueError):
            SH.lane_units(*bad)


# ---------------------------------------------------------------- the lane runner
def _fake_status(root: Path, u: dict, plan=None, completed=True):
    d = root / u["output_dir"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "_status.json").write_text(json.dumps({"id": u["id"], "plan": plan or P.PLAN_ID, "completed": completed,
                                                "num_records": u["expected_records"]}), encoding="utf-8")
    (d / "records.jsonl").write_text(u["id"] + "\n", encoding="utf-8")


def test_sharded_lane_runs_only_its_units_and_writes_its_own_files(tmp_path, monkeypatch):
    monkeypatch.setattr(KL, "DEADLINE_UTC", datetime(2099, 1, 1, tzinfo=timezone.utc))
    ran, fetched, removed = [], [], []

    def fake_run(cmd, cwd=None, env=None, timeout=None):
        u = BY_ID[cmd[cmd.index("scripts.confirm.run_unit") + 1]]
        ran.append((u["id"], env["CUDA_VISIBLE_DEVICES"]))
        _fake_status(tmp_path, u)
        return types.SimpleNamespace(returncode=0)

    def fake_fetch(model, root=None, models_dir=None, **k):
        fetched.append((model, Path(models_dir).name))
        return Path(models_dir) / "model.gguf"

    monkeypatch.setattr(KL.subprocess, "run", fake_run)
    monkeypatch.setattr(KL.fetch, "fetch", fake_fetch)
    monkeypatch.setattr(KL.fetch, "remove", lambda model, root=None, models_dir=None: removed.append(model))
    exp = tmp_path / "export"
    argv = ["--shards", str(N), "--shard", "3", "--gpu", "1", "--models-dir", str(tmp_path / "models"), "--export", str(exp),
            "--stop-epoch", "4102444800"]
    assert KL.main(argv, root=tmp_path) == 0
    mine = SH.lane_units(N, 3, 1)
    assert [r[0] for r in ran] == [u["id"] for u in mine] and {r[1] for r in ran} == {"1"}      # only its units, on its GPU
    assert {m for m, _ in fetched} == {u["model"] for u in mine} and {d for _, d in fetched} == {"gpu1"}   # own model folder
    assert sorted(removed) == sorted({u["model"] for u in mine})
    sums = exp / f"SHA256SUMS_shard3of{N}_gpu1.txt"                                  # one list per lane, named after the lane
    listed = [l.split("  ", 1)[1] for l in sums.read_text().splitlines() if l.strip()]
    assert len(listed) == 2 * len(mine) and all(any(r.startswith(u["output_dir"] + "/") for u in mine) for r in listed)
    assert not list(exp.glob("SHA256SUMS_minicpm*"))
    assert json.loads((exp / f"events_shard3of{N}_gpu1.jsonl").read_text().splitlines()[-1])["kind"] == "finish"
    ran.clear()
    assert KL.main(argv, root=tmp_path) == 0 and not ran                           # resume: finished trials are not redone


def test_lane_mode_arguments_are_exclusive(tmp_path):
    base = ["--gpu", "0", "--models-dir", str(tmp_path), "--export", str(tmp_path / "e"), "--stop-epoch", "1"]
    for extra in (["--model", "minicpm4-8b", "--shard", "1"], [], ["--model", "minicpm4-8b", "--shards", str(N)]):
        with pytest.raises(SystemExit):
            KL.main(extra + base, root=tmp_path)


def test_original_model_mode_still_works(tmp_path, monkeypatch):
    monkeypatch.setattr(KL, "DEADLINE_UTC", datetime(2099, 1, 1, tzinfo=timezone.utc))
    ran = []

    def fake_run(cmd, cwd=None, env=None, timeout=None):
        u = BY_ID[cmd[cmd.index("scripts.confirm.run_unit") + 1]]
        ran.append(u["id"])
        _fake_status(tmp_path, u)
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(KL.subprocess, "run", fake_run)
    monkeypatch.setattr(KL.fetch, "fetch", lambda model, root=None, models_dir=None, **k: Path(models_dir) / "m.gguf")
    monkeypatch.setattr(KL.fetch, "remove", lambda *a, **k: None)
    assert KL.main(["--model", "minicpm4-8b", "--gpu", "0", "--models-dir", str(tmp_path / "m"), "--export", str(tmp_path / "e"),
                    "--stop-epoch", "4102444800"], root=tmp_path) == 0
    assert ran == [u["id"] for u in ALL if u["model"] == "minicpm4-8b"]
    assert (tmp_path / "e" / "SHA256SUMS_minicpm4-8b.txt").exists()


# ---------------------------------------------------------------- the import
def _shard_exports(base: Path, n=N) -> list[Path]:
    folders = []
    for k in range(1, n + 1):
        f = base / f"shard{k}"
        for g in (0, 1):
            lane = SH.lane_units(n, k, g)
            for u in lane:
                _fake_status(f, u)
            KL.write_lane_sums(f, KL.lane_tag(n, k, g), lane)
        folders.append(f)
    return folders


def test_import_handles_eight_shard_folders_at_once(tmp_path, capsys):
    folders = _shard_exports(tmp_path / "in")
    assert len(folders) == 8
    ok, problems, inc = IK.verify_many(folders)
    assert not problems and not inc and len(ok) == 210 and len({u["id"] for u in ok}) == 210
    ok_parent, problems_parent, _ = IK.verify_many([tmp_path / "in"])              # one parent folder holding all eight
    assert not problems_parent and len(ok_parent) == 210
    dest = tmp_path / "laptop"
    assert IK.main([*map(str, folders), "--dest", str(dest)]) == 0                 # report only: nothing copied
    assert not (dest / P.RESULTS).exists()
    assert IK.main([*map(str, folders), "--dest", str(dest), "--apply"]) == 0
    assert all(is_done(u, dest) for u in ALL)
    capsys.readouterr()
    assert IK.main([*map(str, folders), "--dest", str(dest), "--apply"]) == 0      # second time: nothing new
    assert "0 not yet" in capsys.readouterr().out


def test_import_refuses_a_unit_complete_in_two_exports(tmp_path, capsys):
    folders = _shard_exports(tmp_path / "in")
    dup = SH.lane_units(N, 1, 0)[0]
    _fake_status(folders[1], dup)
    KL.write_lane_sums(folders[1], "extra", [dup])
    dest = tmp_path / "laptop"
    assert IK.main([*map(str, folders), "--dest", str(dest), "--apply"]) == 1
    assert "complete in two exports" in capsys.readouterr().out and not (dest / P.RESULTS).exists()


def test_import_refuses_the_wrong_plan_and_foreign_units(tmp_path, capsys):
    folders = _shard_exports(tmp_path / "in")
    u = SH.lane_units(N, 2, 0)[0]
    _fake_status(folders[1], u, plan="plan-confirm-v0")
    KL.write_lane_sums(folders[1], KL.lane_tag(N, 2, 0), SH.lane_units(N, 2, 0))
    ok, problems, _ = IK.verify_many(folders)
    assert any("plan-confirm-v0" in p for p in problems)
    laptop_unit = P.units("laptop")[0]                                             # a laptop unit inside a Kaggle export
    _fake_status(folders[2], laptop_unit)
    KL.write_lane_sums(folders[2], "foreign", [laptop_unit])
    ok, problems, _ = IK.verify_many(folders)
    assert any("not a Kaggle unit" in p for p in problems)
    dest = tmp_path / "laptop"
    assert IK.main([*map(str, folders), "--dest", str(dest), "--apply"]) == 1 and not (dest / P.RESULTS).exists()
    capsys.readouterr()


def test_import_refuses_a_status_naming_another_unit_and_a_missing_file(tmp_path):
    folders = _shard_exports(tmp_path / "in")
    a, b = SH.lane_units(N, 1, 0)[:2]
    st = folders[0] / a["output_dir"] / "_status.json"
    st.write_text(json.dumps({"id": b["id"], "plan": P.PLAN_ID, "completed": True, "num_records": a["expected_records"]}))
    KL.write_lane_sums(folders[0], KL.lane_tag(N, 1, 0), SH.lane_units(N, 1, 0))
    assert any("names another unit" in p for p in IK.verify_many(folders)[1])
    (folders[3] / SH.lane_units(N, 4, 1)[0]["output_dir"] / "records.jsonl").unlink()
    assert any("listed but missing" in p for p in IK.verify_many(folders)[1])


def test_import_leaves_out_incomplete_units_and_restore_keeps_only_the_shard(tmp_path, capsys):
    folders = _shard_exports(tmp_path / "in")
    u = SH.lane_units(N, 1, 0)[0]
    _fake_status(folders[0], u, completed=False)
    KL.write_lane_sums(folders[0], KL.lane_tag(N, 1, 0), SH.lane_units(N, 1, 0))
    ok, problems, inc = IK.verify_many(folders)
    assert not problems and inc == [u["id"]] and len(ok) == 209
    dest = tmp_path / "restore"
    assert IK.main([*map(str, folders), "--dest", str(dest), "--apply", "--shards", str(N), "--shard", "2"]) == 0
    mine = {x["id"] for x in SH.shard_units(N, 2)}
    assert {x["id"] for x in ALL if is_done(x, dest)} == mine                       # only shard 2 restored, nothing of the others
    assert "of other shards ignored" in capsys.readouterr().out


# ---------------------------------------------------------------- the notebook
def test_notebook_uses_the_shard_lanes_and_the_new_stop_date():
    import subprocess
    subprocess.run([sys.executable, str(ROOT / "kaggle" / "confirm" / "make_confirm_notebook.py")], check=True, capture_output=True)
    nb = json.loads((ROOT / "kaggle" / "confirm" / "confirm_runner.ipynb").read_text(encoding="utf-8"))
    src = "\n".join("".join(c["source"]) for c in nb["cells"])
    for needle in ("SHARD_K = None", "SHARD_N = 8", "SESSION_BUDGET_HOURS = 11.0", "HARD_LIMIT_HOURS = 11.75",
                   "EXPECTED_DEADLINE_UTC = \"2026-12-16T18:29:00+00:00\"", "2026-12-16 23:59 IST", "REPO_COMMIT.txt",
                   "\"--shards\", str(SHARD_N), \"--shard\", str(SHARD_K)", "2 x Tesla T4", "kaggle_install"):
        assert needle in src, needle
    assert "2026-12-10" not in src and "plan-confirm-v1 commit" not in src         # the old stop date and commit text are gone
    assert P.DEADLINE_UTC.isoformat() == "2026-12-16T18:29:00+00:00"
