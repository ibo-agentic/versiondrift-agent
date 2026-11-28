"""EXPLORATORY_wrong_calls_w3_reference.md (+ CSV): wrong calls against a reference built from the W3 added tasks only.

    python -m scripts.exploratory.wrong_calls_w3_reference --out <folder>

Runs the rule fixed in analysis/exploratory/EXPLORATORY_PLAN_w3_reference.md (tag plan-w3-reference) before any added-task verdict
was computed: bfcl_simple only; reference = the S3 four-class verdict of the main arm (W3_D / W3_R) on the 91 added tasks only;
scored calls = the main arm (D / R) on the original 100 tasks, 1 / 3 / 5 / 10 trials per call, forced and inconclusive-allowed.
"""

from __future__ import annotations

import csv
import json
from collections import Counter

import numpy as np

from vdanalysis.loader import failure_bucket, record_key, record_score

from ._common import ADDENDUM_DIR, BOOT_REPS, REPO_ROOT, SEED, SEPARATE_PAIR, load_phase2, parse_out, point_label, static
from .wrong_calls_coverage import GROUPS, four_class, kind

SUITE = "bfcl_simple"
MIN_DEFINITE = 8
W3_FOLDER = {"D": "W3_D", "R": "W3_R"}
FILTERS = (("all 10 decisions", lambda pair: True), ("without qwen25->qwen3", lambda pair: pair != SEPARATE_PAIR))
VERS = [(f"{n} trial{'s' if n > 1 else ''}, {'inconclusive allowed' if inc else 'forced'}", n, inc) for n in (1, 3, 5, 10) for inc in (False, True)]
COMPARE = ("3 trials, inconclusive allowed", "10 trials, forced")


class KeyRun:
    """Minimal run object for make_arrays: .keys = (task, condition, drift, fault, trial) -> (score, bucket)."""
    def __init__(self, keys):
        self.keys = keys


def task_ids(path):
    return {json.loads(line)["task_id"] for line in open(path, encoding="utf-8")}


def load_w3(proto, model, added, stress):
    runs = [d for d in (REPO_ROOT / "results_v3" / W3_FOLDER[proto] / model / SUITE).iterdir() if (d / "parsed_results.jsonl").exists()]
    assert len(runs) == 1, (proto, model, runs)
    keys, trials = {}, set()
    for line in open(runs[0] / "parsed_results.jsonl", encoding="utf-8"):
        p = json.loads(line)
        assert p["task_id"] in added, f"{proto}/{model}: {p['task_id']} is not an added task"
        if p["condition"] not in stress:
            continue
        s = record_score(p)
        keys[record_key(p)] = (s, failure_bucket(p, s))
        trials.add(int(p.get("trial_index", 0)))
    assert trials == set(range(10)), (proto, model, trials)
    return KeyRun(keys)


def signature_mix():
    orig = Counter(json.loads(line)["signature"] for line in open(REPO_ROOT / "data" / "bfcl_tasks_provenance.jsonl", encoding="utf-8"))
    add = Counter(json.loads(line)["signature"] for line in open(REPO_ROOT / "data" / "phase2" / "w3_added_bfcl_simple_provenance.jsonl", encoding="utf-8"))
    no, na = sum(orig.values()), sum(add.values())
    sigs = sorted(set(orig) | set(add), key=lambda s: (-(orig[s] + add[s]), s))
    tv = 0.5 * sum(abs(orig[s] / no - add[s] / na) for s in sigs)
    return orig, add, sigs, tv


def run(out):
    cfg, an, cx, flips = load_phase2()
    pairs = [(cfg.pair_name(p), p["old"], p["new"]) for p in cfg.pairs]
    original = task_ids(REPO_ROOT / "data" / "bfcl_tasks.jsonl")
    added = task_ids(REPO_ROOT / "data" / "phase2" / "w3_added_bfcl_simple.jsonl")
    assert len(original) == 100 and len(added) == 91 and not (original & added)
    saved = {(r["protocol"], r["pair"], r["suite"]): r["class4"] for r in csv.DictReader(open(ADDENDUM_DIR / "s3_classes.csv"))}

    # ---------------------------------------------------------------- reference and calls per decision
    dec = {}
    for proto in ("D", "R"):
        w3 = {}
        for pair, old, new in pairs:
            ro, rn = an.run_for(proto, old, SUITE), an.run_for(proto, new, SUITE)
            for r in (ro, rn):
                assert {k[0] for k in r.keys} == original, f"{proto}: main arm is not exactly the original 100 tasks"
            for m in (old, new):
                if m not in w3:
                    w3[m] = load_w3(proto, m, added, cfg.stress)
            ref_diff, ref = four_class(w3[old], w3[new], range(10), cfg.stress)
            d = {"ref": ref, "ref_diff": ref_diff, "aa_ref": saved[(proto + "_AA2", pair, SUITE)], "main_s3": saved[(proto, pair, SUITE)],
                 "forced": {}, "inc": {}, "diff": {}}
            for n, groups in GROUPS.items():
                res = [four_class(ro, rn, g, cfg.stress) for g in groups]
                d["diff"][n] = [p for p, _ in res]
                d["forced"][n] = [point_label(p) for p, _ in res]
                d["inc"][n] = [c for _, c in res]
            dec[(proto, pair)] = d
        print("done", proto, flush=True)

    # ---------------------------------------------------------------- tallies and pair bootstrap (one decision per pair here)
    rng = np.random.default_rng(SEED)
    draws = {}
    for tag, flt in FILTERS:
        P = [p for p, _, _ in pairs if flt(p)]
        idx = rng.integers(0, len(P), size=(BOOT_REPS, len(P)))
        draws[tag] = (P, np.stack([(idx == j).sum(axis=1) for j in range(len(P))], axis=1).astype(float))

    def tally(proto, flt, calls_of):
        t, nref = {}, 0
        for (p, pair), d in dec.items():
            if p != proto or not flt(pair) or d["ref"] == "inconclusive":
                continue
            nref += 1
            v = np.zeros(4)
            for c in calls_of(d):
                k = kind(c, d["ref"])
                v += [1, k in ("mild", "serious"), k != "inconclusive", k == "serious"]
            t[pair] = v
        return t, nref

    def boot(tag, t, num, den):
        P, M = draws[tag]
        A = np.array([t.get(p, np.zeros(4)) for p in P])
        n, dd = M @ A[:, num], M @ A[:, den]
        return np.where(dd > 0, n / np.where(dd > 0, dd, 1), np.nan)

    def q(x):
        return np.nanpercentile(x, 2.5), np.nanpercentile(x, 97.5)

    n_def = {proto: sum(1 for (p, _), d in dec.items() if p == proto and d["ref"] != "inconclusive") for proto in ("D", "R")}
    comparable = {proto: n_def[proto] >= MIN_DEFINITE for proto in ("D", "R")}

    rows, tables = [], {}
    for proto in ("D", "R"):
        for tag, flt in FILTERS:
            lines = []
            for name, n, inc in VERS:
                t, nref = tally(proto, flt, lambda d, n=n, inc=inc: d["inc" if inc else "forced"][n])
                S = sum(t.values()) if t else np.zeros(4)
                calls, wrong, definite, serious = (int(x) for x in S)
                ra, rdf, rc = boot(tag, t, 1, 0), boot(tag, t, 1, 2), boot(tag, t, 2, 0)
                (la, ha), (ld, hd), (lc, hc) = q(ra), q(rdf), q(rc)
                rows.append({"protocol": proto, "decisions": tag, "version": name, "reference_decisions": nref, "calls": calls,
                             "definite_calls": definite, "wrong": wrong, "serious": serious,
                             "coverage": f"{definite / calls:.4f}" if calls else "", "wrong_all": f"{wrong / calls:.4f}" if calls else "",
                             "wrong_definite": f"{wrong / definite:.4f}" if definite else "",
                             "ci95_wrong_all": f"{la:.3f} to {ha:.3f}", "ci95_wrong_definite": f"{ld:.3f} to {hd:.3f}",
                             "ci95_coverage": f"{lc:.3f} to {hc:.3f}"})
                pc = lambda a, b: f"{100 * a / b:.1f}%" if b else "n/a"
                lines.append(f"| {name} | {nref} | {wrong} / {calls} = **{pc(wrong, calls)}** [{100 * la:.1f}, {100 * ha:.1f}] | "
                             f"{wrong} / {definite} = {pc(wrong, definite)} [{100 * ld:.1f}, {100 * hd:.1f}] | "
                             f"{definite} / {calls} = {pc(definite, calls)} [{100 * lc:.1f}, {100 * hc:.1f}] | {serious} |")
            tables[(proto, tag)] = lines

    paired = {}
    for proto in ("D", "R"):
        if not comparable[proto]:
            continue
        for tag, flt in FILTERS:
            a_name, b_name = COMPARE
            va = next(v for v in VERS if v[0] == a_name)
            vb = next(v for v in VERS if v[0] == b_name)
            ta, _ = tally(proto, flt, lambda d: d["inc" if va[2] else "forced"][va[1]])
            tb, _ = tally(proto, flt, lambda d: d["inc" if vb[2] else "forced"][vb[1]])
            res = {}
            for label, num, den in (("over all calls", 1, 0), ("over definite calls", 1, 2)):
                Sa, Sb = sum(ta.values()), sum(tb.values())
                pt = (Sa[num] / Sa[den] if Sa[den] else np.nan) - (Sb[num] / Sb[den] if Sb[den] else np.nan)
                dd = boot(tag, ta, num, den) - boot(tag, tb, num, den)
                lo, hi = q(dd)
                res[label] = (pt, lo, hi, not (lo <= 0 <= hi))
            paired[(proto, tag)] = res

    # ---------------------------------------------------------------- CSV
    with open(out / "EXPLORATORY_wrong_calls_w3_reference.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(out / "EXPLORATORY_wrong_calls_w3_reference_decisions.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["protocol", "upgrade", "suite", "w3_reference_diff_91_added_tasks", "w3_reference_class", "aa_reference_class",
                    "main_10trial_four_class", "main_10trial_forced", "main_10trial_diff_original_100"] +
                   [f"forced_1trial_t{t}" for t in range(10)] + [f"inconclusive_allowed_1trial_t{t}" for t in range(10)] +
                   ["forced_3trial_calls", "inconclusive_allowed_3trial_calls", "forced_5trial_calls", "inconclusive_allowed_5trial_calls"])
        for (proto, pair), d in dec.items():
            w.writerow([proto, pair, SUITE, f"{d['ref_diff']:+.4f}", d["ref"], d["aa_ref"], d["inc"][10][0], d["forced"][10][0], f"{d['diff'][10][0]:+.4f}"]
                       + d["forced"][1] + d["inc"][1] + [" | ".join(d["forced"][3]), " | ".join(d["inc"][3]), " | ".join(d["forced"][5]), " | ".join(d["inc"][5])])

    # ---------------------------------------------------------------- markdown
    orig, add, sigs, tv = signature_mix()
    md = ["**EXPLORATORY, post hoc, not pre-registered. Sensitivity check on bfcl_simple only. Existing data only, no reruns.** "
          "Rule fixed before any added-task verdict was computed: `analysis/exploratory/EXPLORATORY_PLAN_w3_reference.md`, tag plan-w3-reference "
          "(commit c41e909); the plan's disclosure explains why the analysis is not blind. Script: `scripts/exploratory/wrong_calls_w3_reference.py`.\n",
          "# Wrong calls against a reference built from different tasks (W3 added tasks, bfcl_simple)\n",
          "**Reference** = the S3 four-class verdict of the main arm (W3_D / W3_R) on the **91 added bfcl_simple tasks only** (both models, 10 trials, "
          "stress conditions, 95% CI gate for harmful/beneficial, neutral if the 90% interval lies inside +/-0.05, otherwise inconclusive; task bootstrap "
          "B = 10,000, seed 1234). **Scored calls** = the main arm (D / R) on the **original 100 tasks** (no task in common with the reference: checked, 0 of 91). "
          "Decisions: the 10 upgrades on bfcl_simple, per protocol. Bootstrap intervals resample upgrade pairs (here one decision per pair), "
          "B = 10,000, seed 1234.\n",
          "## Pre-check: parameter-type signature mix (task metadata only)\n",
          "| Signature (BFCL stratum) | Original 100 | Added 91 |\n|---|---|---|"]
    for s in sigs:
        md.append(f"| `{s or '(empty)'}` | {orig[s]} ({100 * orig[s] / 100:.0f}%) | {add[s]} ({100 * add[s] / 91:.0f}%) |")
    md.append(f"\nTotal variation distance between the two mixes: {tv:.3f} (0 = identical mix, 1 = no overlap). {len(sigs)} strata.\n")

    md.append("## Reference decisions\n")
    md.append("| Protocol | Upgrade | W3 reference: stress diff on 91 added tasks | W3 reference class | A/A reference class (original tasks) | "
              "Main run, 10 trials: diff on original 100 / four-class / forced |\n|---|---|---|---|---|---|")
    for (proto, pair), d in dec.items():
        md.append(f"| {proto} | {pair} | {d['ref_diff']:+.3f} | **{d['ref']}** | {d['aa_ref']} | {d['diff'][10][0]:+.3f} / {d['inc'][10][0]} / {d['forced'][10][0]} |")
    md.append("")
    for proto in ("D", "R"):
        both = [(d["ref"], d["aa_ref"]) for (p, _), d in dec.items() if p == proto and "inconclusive" not in (d["ref"], d["aa_ref"])]
        md.append(f"- **{proto}:** W3 reference definite in **{n_def[proto]} of 10** decisions "
                  f"({'meets' if comparable[proto] else 'below'} the plan's minimum of {MIN_DEFINITE}; "
                  f"{'method comparison allowed' if comparable[proto] else 'descriptive only, no method comparison'}). "
                  f"W3 and A/A references both definite in {len(both)}; they agree in {sum(a == b for a, b in both)} of {len(both)}.")
    md.append("")

    md.append("## Wrong calls by trials per call\n")
    md.append("Cells: wrong / calls, wrong / definite calls, definite / calls (coverage), each with a 95% interval over upgrade pairs. "
              "Decisions whose W3 reference is inconclusive are left out. Serious = harmful vs beneficial.\n")
    for proto in ("D", "R"):
        for tag, _ in FILTERS:
            md.append(f"### {proto}, {tag}" + ("" if comparable[proto] else " (descriptive only: fewer than 8 definite references)") + "\n")
            md.append("| Version | Reference decisions | Wrong / all calls | Wrong / definite calls | Coverage | Serious |\n|---|---|---|---|---|---|")
            md.extend(tables[(proto, tag)])
            md.append("")

    md.append(f"## Method comparison: {COMPARE[0]} minus {COMPARE[1]}\n")
    md.append("Paired bootstrap over upgrade pairs (both methods scored on the same resample). Per the plan, one method is called better only if the 95% CI excludes 0.\n")
    if paired:
        md.append("| Protocol | Decisions | Rate | Difference (pts) | 95% CI (pts) | CI excludes 0? |\n|---|---|---|---|---|---|")
        for (proto, tag), res in paired.items():
            for label, (pt, lo, hi, ex) in res.items():
                md.append(f"| {proto} | {tag} | wrong {label} | {100 * pt:+.1f} | {100 * lo:+.1f} to {100 * hi:+.1f} | {'yes' if ex else 'no'} |")
    skipped = [p for p in ("D", "R") if not comparable[p]]
    if skipped:
        md.append(f"\nNot computed for {', '.join(skipped)}: fewer than {MIN_DEFINITE} definite references (plan, interpretation rule 3).")
    md.append("")
    md.append(static("wrong_calls_w3_reference_summary"))
    (out / "EXPLORATORY_wrong_calls_w3_reference.md").write_text("\n".join(md), encoding="utf-8")
    return ["EXPLORATORY_wrong_calls_w3_reference.md", "EXPLORATORY_wrong_calls_w3_reference.csv", "EXPLORATORY_wrong_calls_w3_reference_decisions.csv"]


if __name__ == "__main__":
    print(run(parse_out(__doc__)))
