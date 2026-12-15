"""EXPLORATORY / POST HOC. Analysis of the full-precision check with the rule fixed in analysis/exploratory/FULLPREC_PLAN.md.

    python -m scripts.exploratory.fullprec.analyze_fullprec [--root results_exploratory/fullprec] [--out analysis/exploratory]

Decision rule (fixed before any run): the flip REPRODUCES iff the upgrade stress difference (new minus old, mean of the schema_drift and
fault_reporting differences, the study's vdanalysis.stats.compare) is below -0.05 under D AND not below -0.05 under F2 (old model's D
records vs the new model's thinking-off records). Anything else = DOES NOT REPRODUCE. Also reported: truncation rate under D per model,
and, for comparison only, the same numbers from the llama.cpp confirmation round (same pair, suite, tasks; trials 0-2 and all 10)."""
from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from .plan import N_TRIALS, NEW, OLD, PLAN_ID, REPO_ROOT, RESULTS, STRESS, SUITE, THRESHOLD, units


def rd(x: float) -> float:
    return round(float(x), 9)


def decide(d_diff: float, f2_diff: float, thr: float = THRESHOLD) -> dict:
    d_below, f2_below = rd(d_diff) < -thr, rd(f2_diff) < -thr
    reproduces = d_below and not f2_below
    why = ("D below -0.05 and F2 not below -0.05" if reproduces else
           "D is not below -0.05 (no flip under D)" if not d_below else "F2 is also below -0.05 (flip not removed by thinking off)")
    return {"d_below": d_below, "f2_below": f2_below, "reproduces": reproduces, "verdict": "reproduces" if reproduces else "does not reproduce", "why": why}


class Source:
    """Merged runs of one results root (full-precision or the llama.cpp confirmation round), trials restricted to `trials`."""
    def __init__(self, root: Path, layout: str):
        self.root, self.layout, self._cache = Path(root), layout, {}

    def run(self, cond: str, model: str, trials: int):
        k = (cond, model, trials)
        if k not in self._cache:
            from vdanalysis.phase2.config import PartSpec
            from vdanalysis.phase2.merge import merge_parts
            parts = []
            for t in range(trials):
                d = self.root / cond / model / SUITE / f"t{t:02d}"
                try:
                    s = json.loads((d / "_status.json").read_text(encoding="utf-8"))
                except Exception:
                    self._cache[k] = None
                    return None
                if not s.get("completed"):
                    self._cache[k] = None
                    return None
                parts.append((d / s["run_id"], PartSpec(root="x", trial_offset=t), True))
            self._cache[k] = merge_parts(cond, model, SUITE, parts, 1234, trials)
        return self._cache[k]


def truncation(run_dirs, stress_only=False) -> dict:
    n = t = 0
    for d in run_dirs:
        with open(Path(d) / "raw_outputs.jsonl", encoding="utf-8") as fr, open(Path(d) / "parsed_results.jsonl", encoding="utf-8") as fp:
            for lr, lp in zip(fr, fp):
                if stress_only and json.loads(lp)["condition"] not in STRESS:
                    continue
                n += 1
                t += bool(json.loads(lr).get("truncated"))
    return {"records": n, "truncated": t, "rate": t / n if n else None}


def summarize(src: Source, trials: int, thr: float = THRESHOLD) -> dict | None:
    from vdanalysis.stats import compare
    old_d, new_d, new_f2 = src.run("D", OLD, trials), src.run("D", NEW, trials), src.run("F2", NEW, trials)
    if None in (old_d, new_d, new_f2):
        return None
    stress = list(STRESS)
    cd = compare(old_d, new_d, stress, thr, 10, 1234, with_ci=False)
    cf = compare(old_d, new_f2, stress, thr, 10, 1234, with_ci=False)
    out = {"trials": trials, "D": {"diff": cd.diff, "mean_old": cd.mean_old, "mean_new": cd.mean_new, "n": cd.n_records},
           "F2": {"diff": cf.diff, "mean_old": cf.mean_old, "mean_new": cf.mean_new, "n": cf.n_records}, **decide(cd.diff, cf.diff, thr)}
    dirs = lambda cond, model: [Path(d) for d in getattr(src.run(cond, model, trials), "parts", [])]
    out["truncation_D"] = {m: {"all_conditions": truncation(dirs("D", m)), "stress_conditions": truncation(dirs("D", m), True)} for m in (OLD, NEW)}
    out["truncation_F2_new"] = truncation(dirs("F2", NEW))
    return out


def prompts_match(fp: Source, ref: Source) -> dict:
    a, b = fp.run("D", NEW, 1), ref.run("D", NEW, 1)
    if a is None or b is None:
        return {"checked": 0, "mismatch": None}
    keys = set(a.prompts) & set(b.prompts)
    return {"checked": len(keys), "mismatch": sum(a.prompts[k] != b.prompts[k] for k in keys)}


def build(root: Path, ref_root: Path) -> dict:
    fp, ref = Source(root, "fullprec"), Source(ref_root, "confirm")
    res = {"plan": PLAN_ID, "fullprec": summarize(fp, N_TRIALS), "reference_llama_cpp_trials_0_2": summarize(ref, N_TRIALS),
           "reference_llama_cpp_trials_0_9": summarize(ref, 10), "prompt_hash_match_with_llama_cpp_runs": prompts_match(fp, ref)}
    return res


def pct(x) -> str:
    return "n/a" if x is None else f"{100 * x:.1f}%"


def fmt(r: dict | None) -> str:
    if r is None:
        return "not available (units missing or incomplete)"
    return (f"D diff {r['D']['diff']:+.3f}, F2 diff {r['F2']['diff']:+.3f} -> **{r['verdict']}** ({r['why']})")


def render(res: dict) -> str:
    f = res["fullprec"]
    md = ("**EXPLORATORY / POST HOC - not pre-registered. Full-precision (fp16) check of the Qwen2.5-3B -> Qwen3-4B flip; 3 trials, bfcl_simple. "
          "Decision rule fixed in FULLPREC_PLAN.md before any run.**\n\n# Full-precision check: results\n\n")
    md += "## Decision\n\n" + (f"**{f['verdict'].upper()}.** {fmt(f)}\n\n" if f else "Not available.\n\n")
    if f:
        md += "| Quantity | Value |\n|---|---|\n"
        md += f"| Upgrade stress diff under D (Qwen2.5-3B D -> Qwen3-4B D) | {f['D']['diff']:+.4f} (old {f['D']['mean_old']:.3f}, new {f['D']['mean_new']:.3f}) |\n"
        md += f"| Upgrade stress diff under F2 (Qwen2.5-3B D -> Qwen3-4B thinking off) | {f['F2']['diff']:+.4f} (new {f['F2']['mean_new']:.3f}) |\n"
        for m in (OLD, NEW):
            t = f["truncation_D"][m]
            md += f"| Truncation rate under D, {m} (all conditions / stress conditions) | {pct(t['all_conditions']['rate'])} / {pct(t['stress_conditions']['rate'])} |\n"
        md += f"| Truncation rate under F2, {NEW} | {pct(f['truncation_F2_new']['rate'])} |\n\n"
    md += "## For comparison: the same quantities from the llama.cpp (4-bit GGUF) confirmation round, same pair, suite and tasks\n\n"
    md += f"- Trials 0-2 (the trials run here): {fmt(res['reference_llama_cpp_trials_0_2'])}\n- All 10 trials: {fmt(res['reference_llama_cpp_trials_0_9'])}\n"
    for key, lab in (("reference_llama_cpp_trials_0_2", "trials 0-2"), ("reference_llama_cpp_trials_0_9", "all 10 trials")):
        r = res[key]
        if r:
            md += f"- llama.cpp truncation under D, {lab}: " + ", ".join(f"{m} {pct(r['truncation_D'][m]['all_conditions']['rate'])}" for m in (OLD, NEW)) + "\n"
    pm = res["prompt_hash_match_with_llama_cpp_runs"]
    md += f"\nPrompt check: {pm['checked']} (task, condition) prompts compared by SHA-256 with the llama.cpp runs, {pm['mismatch']} differ.\n"
    md += ("\n**Reading rules.** The rule is a yes/no on two point-gate labels from 3 trials (1 greedy, 2 sampled) of one suite: it is not a confidence statement. "
           "A 'does not reproduce' with D close to -0.05 is a boundary case, not evidence of absence.\n")
    return md


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(REPO_ROOT / RESULTS))
    ap.add_argument("--ref-root", default=str(REPO_ROOT / "results_confirm"))
    ap.add_argument("--out", default=str(REPO_ROOT / "analysis" / "exploratory"))
    a = ap.parse_args(argv)
    res = build(Path(a.root), Path(a.ref_root))
    out = Path(a.out)
    (out / "FULLPREC_results.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    (out / "FULLPREC_results.md").write_text(render(res), encoding="utf-8")
    print(render(res))


if __name__ == "__main__":
    main()
