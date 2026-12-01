"""Analysis of the confirmation round (PLAN_CONFIRM.md, tag plan-confirm-v1). Reuses the main study's functions by import:
vdanalysis.stats.compare (stress diff and D point-gate label), vdanalysis.phase2.merge.merge_parts (joins the 10 trial runs, checks
prompts and seeds), vdanalysis.loader.record_score / record_key, and the gate settings of configs/analysis_phase2.yaml.

    python -m scripts.confirm.analyze_confirm                       # the round, from results_confirm/
    python -m scripts.confirm.analyze_confirm --validate-main-study # Prediction 1 on the main study's qwen25->qwen3 (D, F1, F2)

Writes analysis/confirm/CONFIRM_results.md and .json (or CONFIRM_validation_main_study.md / .json)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from .plan_confirm import N_TRIALS, NONTHINKING_PAIRS, PLAN_ID, REPO_ROOT, RESULTS, SUITES, THINKING_PAIRS

sys.path.insert(0, str(REPO_ROOT))
CONFIG = REPO_ROOT / "configs" / "analysis_phase2.yaml"
OUT = REPO_ROOT / "analysis" / "confirm"
BOOT_B, BOOT_SEED = 10_000, 1234
MECH_SHARE = 0.5
MAIN_STUDY_NONTHINKING = ["mistral_v01->mistral_v02", "mistral_v02->mistral_v03", "qwen2->qwen25", "llama3->llama31",
                          "phi3_mini->phi35_mini", "phi35_mini->phi4_mini", "granite30->granite31", "granite31->granite32",
                          "gemma2_2b->gemma3_4b"]


def gate_cfg():
    from vdanalysis.phase2.config import load_phase2_config
    return load_phase2_config(str(CONFIG))


# ---------------------------------------------------------------- data sources
class ConfirmSource:
    """Runs of the round from results_confirm/<cond>/<model>/<suite>/tNN/. A (condition, model, suite) exists only when all 10
    trials are complete; otherwise run() returns None."""
    seed_base = {"D": 1234, "F1": 1234, "F2": 1234, "D_RERUN": 5678}

    def __init__(self, root: Path = REPO_ROOT / RESULTS):
        self.root = Path(root)
        self._cache = {}

    def _parts(self, cond, model, suite):
        out = []
        for t in range(N_TRIALS):
            d = self.root / cond / model / suite / f"t{t:02d}"
            try:
                s = json.loads((d / "_status.json").read_text(encoding="utf-8"))
            except Exception:
                return None
            if not s.get("completed") or s.get("plan") != PLAN_ID:
                return None
            out.append((d / s["run_id"], t))                      # the trial's own run folder (location-independent)
        return out

    def run(self, cond, model, suite):
        k = (cond, model, suite)
        if k not in self._cache:
            parts = self._parts(cond, model, suite)
            if parts is None:
                self._cache[k] = None
            else:
                from vdanalysis.phase2.config import PartSpec
                from vdanalysis.phase2.merge import merge_parts
                self._cache[k] = merge_parts(cond, model, suite, [(d, PartSpec(root="confirm", trial_offset=t), True) for d, t in parts],
                                             self.seed_base[cond], N_TRIALS)
        return self._cache[k]

    def run_dirs(self, cond, model, suite):
        parts = self._parts(cond, model, suite)
        return [d for d, _ in parts] if parts else []


class MainStudySource:
    """The main study's merged runs (Phase2Analysis.run_for), for the validation and for pooling. D_RERUN = D_AA2."""
    MAP = {"D": "D", "F1": "F1", "F2": "F2", "D_RERUN": "D_AA2"}

    def __init__(self):
        from vdanalysis.phase2.analysis import Phase2Analysis
        self.an = Phase2Analysis(gate_cfg(), with_ci=False, allow_missing=True)

    def run(self, cond, model, suite):
        return self.an.run_for(self.MAP[cond], model, suite)

    def run_dirs(self, cond, model, suite):
        r = self.run(cond, model, suite)
        return list(getattr(r, "parts", None) or ([r.path] if r is not None else []))


def failing_cutoff(source, cond, model, suite, stress) -> dict:
    """For the stress records of one run: how many trials failed, and how many of the failing ones hit the token limit."""
    from vdanalysis.loader import record_score
    n = fail = fail_cut = cut = 0
    for d in source.run_dirs(cond, model, suite):
        d = Path(d)
        with open(d / "parsed_results.jsonl", encoding="utf-8") as fp, open(d / "raw_outputs.jsonl", encoding="utf-8") as fr:
            for lp, lr in zip(fp, fr):
                p, r = json.loads(lp), json.loads(lr)
                if p["condition"] not in stress:
                    continue
                n += 1
                tr = bool(r.get("truncated"))
                cut += tr
                if record_score(p) < 1.0:
                    fail += 1
                    fail_cut += tr
    return {"records": n, "failing": fail, "failing_cut_off": fail_cut, "cut_off": cut,
            "failing_cut_off_share": fail_cut / fail if fail else None, "cut_off_rate": cut / n if n else None}


# ---------------------------------------------------------------- verdicts
def verdict(source, cfg, cond, old, new, suite):
    """Point-gate verdict (protocol D gate, +-0.05) of old -> new under one condition. F2 of a model without a thinking mode = its
    D records (PLAN_CONFIRM.md; as in the main study). Returns None if a run is missing."""
    from vdanalysis.stats import compare
    ro = source.run("D" if cond == "F2" else cond, old, suite)
    rn = source.run(cond, new, suite)
    if ro is None or rn is None:
        return None
    c = compare(ro, rn, cfg.stress, cfg.threshold, cfg.reps, cfg.seed, with_ci=False)
    return {"label": c.label_point, "diff": c.diff, "n_records": c.n_records}


def band(n_show: int) -> str:
    """PLAN_CONFIRM.md Prediction 1, fixed: 4/4 or 3/4 supported; 2/4 partly supported; 0-1/4 not supported."""
    return "supported" if n_show >= 3 else "partly supported" if n_show == 2 else "not supported"


# PLAN_CONFIRM.md Prediction 1, family-level statement (fixed now; the bands above are unchanged).
QWEN_PAIRS = ("qwen2.5-3b->qwen3-4b", "qwen2.5-1.5b->qwen3-1.7b")
NON_QWEN_PAIRS = ("smollm2-1.7b->smollm3-3b", "minicpm4-8b->minicpm4.1-8b")


def family(p1: dict) -> dict | None:
    """Qwen and non-Qwen thinking pairs reported separately. 'Extends beyond Qwen' iff at least 1 of the 2 non-Qwen pairs shows
    the pattern; 'holds across all tested families' iff both non-Qwen pairs and at least 1 Qwen pair show it. A not-run pair counts
    as not showing. None when the result does not cover exactly the 4 plan pairs (e.g. the main-study validation)."""
    by = {p["pair"]: p for p in p1["pairs"]}
    if set(by) != set(QWEN_PAIRS) | set(NON_QWEN_PAIRS):
        return None

    def grp(names):
        return {"pairs": {n: ("not run" if by[n]["status"] != "run" else "yes" if by[n]["shows_pattern"] else "no") for n in names},
                "n_show": sum(bool(by[n]["shows_pattern"]) for n in names), "n_pairs": len(names),
                "not_run": [n for n in names if by[n]["status"] != "run"]}

    q, nq = grp(QWEN_PAIRS), grp(NON_QWEN_PAIRS)
    beyond = nq["n_show"] >= 1
    all_fam = nq["n_show"] == len(NON_QWEN_PAIRS) and q["n_show"] >= 1
    statement = ("the pattern holds across all tested families" if all_fam else
                 "the pattern extends beyond Qwen (not across all tested families)" if beyond else
                 "the pattern is not shown to extend beyond Qwen")
    return {"qwen": q, "non_qwen": nq, "extends_beyond_qwen": beyond, "holds_across_all_families": all_fam, "statement": statement}


def fmt_family(f: dict) -> str:
    def part(g):
        return ", ".join(f"{n}: {v}" for n, v in g["pairs"].items())
    return (f"**Family-level:** Qwen pairs {f['qwen']['n_show']} of 2 ({part(f['qwen'])}); non-Qwen pairs {f['non_qwen']['n_show']} "
            f"of 2 ({part(f['non_qwen'])}) -> **{f['statement']}**. Not-run pairs count as not showing.\n")


def prediction1(source, cfg, pairs=THINKING_PAIRS, check_complete=True, want_cutoff=True) -> dict:
    out = []
    for name, old, new, _, _ in pairs:
        suites = {}
        complete = True
        for s in SUITES:
            v = {c: verdict(source, cfg, c, old, new, s) for c in ("D", "F1", "F2")}
            if any(v[c] is None for c in ("D", "F1")):
                complete = False
            f2_missing = v["F2"] is None
            pattern = None if (v["D"] is None or v["F1"] is None) else (
                v["D"]["label"] == "harmful" and v["F1"]["label"] != "harmful" and (not f2_missing and v["F2"]["label"] != "harmful"))
            cut = failing_cutoff(source, "D", new, s, cfg.stress) if (want_cutoff and v["D"] is not None) else None
            suites[s] = {"D": v["D"], "F1": v["F1"], "F2": v["F2"], "F2_missing": f2_missing, "pattern": bool(pattern),
                         "newer_D_cutoff": cut,
                         "mechanism_consistent": (bool(pattern) and cut is not None and cut["failing_cut_off_share"] is not None
                                                  and cut["failing_cut_off_share"] >= MECH_SHARE) if pattern else None}
            if v["F2"] is None:
                complete = complete and False
        rerun_ok = all(source.run("D_RERUN", m, s) is not None for m in (old, new) for s in SUITES) if check_complete else True
        status = "run" if (complete and rerun_ok) else "not run"
        n_suites = sum(suites[s]["pattern"] for s in SUITES)
        out.append({"pair": name, "status": status, "suites": suites, "suites_with_pattern": n_suites,
                    "shows_pattern": status == "run" and n_suites >= 2})
    n_show = sum(p["shows_pattern"] for p in out)
    res = {"pairs": out, "n_pairs": len(out), "n_show": n_show, "band": band(n_show),
           "not_run": [p["pair"] for p in out if p["status"] != "run"]}
    res["family"] = family(res)
    return res


def _pair_boot(per_pair: dict[str, list[tuple[int, int]]], B=BOOT_B, seed=BOOT_SEED):
    """per_pair: pair -> [(f1_flip, rerun_flip)] per decision. Excess = mean F1 flip - mean rerun flip over decisions; 95%
    percentile interval from resampling whole pairs."""
    names = sorted(per_pair)
    A = [np.array(per_pair[n], dtype=float).reshape(-1, 2) for n in names]
    allr = np.vstack(A)
    point = float(allr[:, 0].mean() - allr[:, 1].mean())
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(B):
        pick = rng.integers(0, len(names), len(names))
        m = np.vstack([A[i] for i in pick])
        vals.append(m[:, 0].mean() - m[:, 1].mean())
    return {"excess": point, "ci95": [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))],
            "f1_flip_rate": float(allr[:, 0].mean()), "rerun_flip_rate": float(allr[:, 1].mean()),
            "decisions": int(len(allr)), "pairs": len(names)}


def flips(source, cfg, pairs) -> tuple[dict, list]:
    """Per fully finished pair: (F1 flip, rerun flip) per suite. A pair with any missing run contributes nothing (no row, no decision):
    it is reported as 'not run', never partly (PLAN_CONFIRM.md section 7)."""
    per_pair, rows = {}, []
    for name, old, new in pairs:
        dec, pair_rows = [], []
        for s in SUITES:
            v = {c: verdict(source, cfg, c, old, new, s) for c in ("D", "F1", "D_RERUN")}
            if any(x is None for x in v.values()):
                dec = None
                break
            f1, rr = int(v["F1"]["label"] != v["D"]["label"]), int(v["D_RERUN"]["label"] != v["D"]["label"])
            dec.append((f1, rr))
            pair_rows.append({"pair": name, "suite": s, **{f"{c}_label": v[c]["label"] for c in v}, "f1_flip": f1, "rerun_flip": rr})
        if dec is not None:
            per_pair[name] = dec
            rows.extend(pair_rows)
    return per_pair, rows


def public_p1(p1: dict) -> dict:
    """The reportable form of a Prediction 1 result: a 'not run' pair keeps only its name and status (no verdict, no suite count),
    so an unfinished pair is never partly reported (PLAN_CONFIRM.md section 7)."""
    pairs = [p if p["status"] == "run" else {"pair": p["pair"], "status": "not run", "shows_pattern": False} for p in p1["pairs"]]
    return {**p1, "pairs": pairs}


def prediction2(source, cfg, main_source=None, pairs=NONTHINKING_PAIRS) -> dict:
    per_pair, rows = flips(source, cfg, [(n, o, w) for n, o, w, _, _ in pairs])
    res = {"decisions": rows, "not_run": [p[0] for p in pairs if p[0] not in per_pair]}
    res["round"] = _pair_boot(per_pair) if per_pair else None
    if main_source is not None:
        main_pairs = [(n, *n.split("->")) for n in MAIN_STUDY_NONTHINKING]
        mp, mrows = flips(main_source, cfg, main_pairs)
        res["main_study"] = _pair_boot(mp)
        res["main_study_decisions"] = mrows
        # pooling rule (PLAN_CONFIRM.md): all decisions of both sets, equal weight per decision, one pair-level bootstrap over the
        # union of pairs (each pair resampled with its 3 suites)
        res["pooled"] = _pair_boot({**{f"confirm:{k}": v for k, v in per_pair.items()}, **{f"main:{k}": v for k, v in mp.items()}})
    return res


# ---------------------------------------------------------------- reporting
def fmt_p1(p1) -> list[str]:
    L = ["| Pair | Status | Suite | D: diff / label | F1: diff / label | F2: diff / label | Pattern | Newer model D cut-off rate | "
         "Failing D trials cut off |", "|---|---|---|---|---|---|---|---|---|"]
    for p in public_p1(p1)["pairs"]:
        if p["status"] != "run":
            L.append(f"| **{p['pair']}** | **not run** | (all) | not reported | not reported | not reported | counts as not showing the pattern | | |")
            continue
        for s, v in p["suites"].items():
            f = lambda x: f"{x['diff']:+.3f} / {x['label']}" if x else "missing"
            c = v["newer_D_cutoff"]
            L.append(f"| {p['pair']} | {p['status']} | {s} | {f(v['D'])} | {f(v['F1'])} | {f(v['F2'])} | {'yes' if v['pattern'] else 'no'} | "
                     f"{(100 * c['cut_off_rate']):.1f}% |" if c and c["cut_off_rate"] is not None else
                     f"| {p['pair']} | {p['status']} | {s} | {f(v['D'])} | {f(v['F1'])} | {f(v['F2'])} | {'yes' if v['pattern'] else 'no'} | n/a |")
            if c and c["failing"]:
                L[-1] += f" {c['failing_cut_off']} / {c['failing']} ({100 * c['failing_cut_off_share']:.0f}%) |"
            else:
                L[-1] += " n/a |"
        L.append(f"| **{p['pair']}** | | | | | | **{p['suites_with_pattern']} of 3 suites; shows the pattern: "
                 f"{'yes' if p['shows_pattern'] else 'no'}** | | |")
    return L


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validate-main-study", action="store_true")
    ap.add_argument("--results", default=str(REPO_ROOT / RESULTS))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = gate_cfg()
    if a.validate_main_study:
        src = MainStudySource()
        p1 = prediction1(src, cfg, pairs=[("qwen25->qwen3", "qwen25", "qwen3", "thinking", "laptop")], check_complete=False)
        L = [f"**Validation of the Prediction 1 code on the main study (not a confirmation result).** {PLAN_ID}, "
             "scripts/confirm/analyze_confirm.py on the existing qwen25 -> qwen3 records (D, F1, F2; F2 of qwen25 = its D records).\n",
             *fmt_p1(p1)]
        (out / "CONFIRM_validation_main_study.md").write_text("\n".join(L) + "\n", encoding="utf-8")
        (out / "CONFIRM_validation_main_study.json").write_text(json.dumps(p1, indent=1), encoding="utf-8")
        print("\n".join(L))
        return 0
    src = ConfirmSource(Path(a.results))
    p1 = prediction1(src, cfg)
    p2 = prediction2(src, cfg, main_source=MainStudySource())
    L = [f"# Confirmation round ({PLAN_ID})\n", "Kept separate from the main study's P1-P7 and S1-S9.\n",
         "## Prediction 1 (confirmatory): thinking pairs\n", *fmt_p1(p1),
         f"\n**{p1['n_show']} of 4 thinking pairs show the pattern -> {p1['band']}.** Not run: {p1['not_run'] or 'none'}.\n",
         fmt_family(p1["family"]),
         "## Prediction 2 (estimation only): non-thinking pairs, F1 flip rate minus rerun flip rate\n"]
    for k in ("round", "main_study", "pooled"):
        v = p2.get(k)
        if v:
            L.append(f"- {k}: excess {100 * v['excess']:+.1f} pts (F1 flips {100 * v['f1_flip_rate']:.1f}%, rerun flips "
                     f"{100 * v['rerun_flip_rate']:.1f}%), 95% CI {100 * v['ci95'][0]:+.1f} to {100 * v['ci95'][1]:+.1f} pts; "
                     f"{v['decisions']} decisions, {v['pairs']} pairs")
    L.append(f"- Not run: {p2['not_run'] or 'none'}")
    (out / "CONFIRM_results.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (out / "CONFIRM_results.json").write_text(json.dumps({"prediction1": public_p1(p1), "prediction2": p2}, indent=1, default=str), encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
