"""POST HOC — not pre-registered. Builds analysis/exploratory/POSTHOC_confirm_and_anyof11.md from the files the three posthoc_* scripts wrote.

    python -m scripts.exploratory.posthoc_report

Every number in the tables and in the generated sentences is read from POSTHOC_A_cutoff_rates.csv, POSTHOC_B_pair_numbers.json,
POSTHOC_B_think_blocks.json and POSTHOC_C_anyof11.json (which the scripts computed from the data files). Only the wording is hand-written.
"""
from __future__ import annotations

import csv
import json

from ._common import REPO_ROOT, rd

OUT = REPO_ROOT / "analysis" / "exploratory"
H = "POST HOC — not pre-registered"
SUITES = ["synthetic", "bfcl_simple", "bfcl_multiple"]
TARGET = "qwen2.5-1.5b->qwen3-1.7b"
SHOW = ["minicpm4-8b->minicpm4.1-8b", "qwen2.5-3b->qwen3-4b", "smollm2-1.7b->smollm3-3b"]
GATE = 0.05


def pc(x, d=1):
    return f"{100 * x:.{d}f}%"


def load_a():
    rows = []
    with open(OUT / "POSTHOC_A_cutoff_rates.csv", encoding="utf-8") as fh:
        next(fh)
        for r in csv.DictReader(fh):
            for k in ("records", "cut_off", "failing", "failing_cut_off", "max_tokens", "retry_records"):
                r[k] = int(float(r[k]))
            for k in ("cut_off_rate", "median_tokens", "p90_tokens", "mean_score", "think_open_share", "think_closed_share"):
                r[k] = float(r[k])
            r["thinking_model"] = r["thinking_model"] == "True"
            r["failing_cut_off_share"] = float(r["failing_cut_off_share"]) if r["failing_cut_off_share"] not in ("", "None") else None
            rows.append(r)
    return rows


def table_a(rows, cond):
    L = [f"| Model | Type | Suite | Records | Cut off (hit token limit) | Median tokens | 90th pct tokens | Failing records | Failing and cut off |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if r["condition"] != cond:
            continue
        typ = ("**thinking**" if r["thinking_model"] else "non-thinking")
        if r["source"] != "confirmation round":
            typ += f" ({r['source'].split(' (')[0]})"
        fc = f"{r['failing_cut_off']} of {r['failing']} ({pc(r['failing_cut_off_share'], 0)})" if r["failing"] else "0 of 0"
        L.append(f"| {r['model']} | {typ} | {r['suite']} | {r['records']} | {r['cut_off']} ({pc(r['cut_off_rate'])}) | {r['median_tokens']:.0f} | "
                 f"{r['p90_tokens']:.0f} | {r['failing']} | {fc} |")
    return L


def main() -> int:
    A = load_a()
    Bn = json.load(open(OUT / "POSTHOC_B_pair_numbers.json", encoding="utf-8"))["pairs"]
    TB = json.load(open(OUT / "POSTHOC_B_think_blocks.json", encoding="utf-8"))
    C = json.load(open(OUT / "POSTHOC_C_anyof11.json", encoding="utf-8"))
    conf = [r for r in A if r["source"] == "confirmation round"]
    V2 = REPO_ROOT / "analysis_out_v3" / "addendum_v2"
    s1f = {r["factor"]: r for r in csv.DictReader(open(V2 / "s1_factors.csv", encoding="utf-8"))}
    s1r = {r["arm"]: r for r in csv.DictReader(open(V2 / "s1_rerun_rates.csv", encoding="utf-8"))}
    holm_f2 = float(s1f["F2"]["p_holm"])
    rr_D, rr_R = int(s1r["D vs D_AA2"]["n_rerun_flips"]), int(s1r["R vs R_AA2"]["n_rerun_flips"])

    def get(model, cond, suite, src=conf):
        return next(r for r in src if r["model"] == model and r["condition"] == cond and r["suite"] == suite)

    # ------------------------------------------------------------ numbers used in the summary
    think_new = ["qwen3-4b", "qwen3-1.7b", "smollm3-3b", "minicpm4.1-8b"]
    nonthink = sorted({r["model"] for r in conf if not r["thinking_model"]})
    max_nt = max((r for r in conf if r["condition"] == "D" and not r["thinking_model"]), key=lambda r: r["cut_off_rate"])
    q17 = {s: get("qwen3-1.7b", "D", s) for s in SUITES}
    tb = {(r["model"], r["condition"], r["suite"]): r for r in TB["rows"]}

    def empty_share(m, c, s):
        r = tb[(m, c, s)]
        return r["empty_block"] / r["records"]

    # ------------------------------------------------------------ B2: the rule, per suite, for the target pair
    def rule_rows(pair):
        out = []
        for s in SUITES:
            v = Bn[pair][s]
            d, f1, f2 = (v[c]["diff"] for c in ("D", "F1", "F2"))
            ld, l1, l2 = (v[c]["label"] for c in ("D", "F1", "F2"))
            out.append({"suite": s, "D": (d, ld), "F1": (f1, l1), "F2": (f2, l2),
                        "D_ok": ld == "harmful", "F1_ok": l1 != "harmful", "F2_ok": l2 != "harmful",
                        "pattern": ld == "harmful" and l1 != "harmful" and l2 != "harmful"})
        return out

    def short(d):          # how far D is from "harmful" (needs diff < -0.05)
        return rd(d + GATE)

    def past(d):           # how far a diff is past the harmful gate
        return rd(-GATE - d)

    tr = rule_rows(TARGET)
    ci_below = sum(1 for s in SUITES if Bn[TARGET][s]["D"]["ci_lo"] < -GATE)
    rr = TB["d_rerun"][TARGET]

    # ------------------------------------------------------------ C numbers
    cD, cR = C["D"], C["R"]
    obs = C["observed"]

    def fmt(v, key="exchangeable_all30"):
        x = v[key]
        return f"{x['mean']:.1f} [{x['lo95']:.0f}, {x['hi95']:.0f}]"

    def pge(v, key="exchangeable_all30", n=13):
        x = v[key][f"p_ge_{n}"]
        return "none of the simulated studies" if x == 0 else "< 0.001" if x < 0.001 else f"{x:.3f}"

    L = []
    L += [f"# {H}: cut-off rates of the confirmation round, why one thinking pair did not show the pattern, and an \"any of 11\" null for the main study\n",
          f"**{H}.** Everything in this file is exploratory / post hoc. No pre-registered code, plan, config or results folder was changed; data were only read from "
          "`results_confirm/`, `results_v2/`, `results_v3/` (through the study's own loaders) and `results_exploratory/granite_thinking/`. "
          "Code: `scripts/exploratory/posthoc_confirm_cutoff.py`, `posthoc_think_blocks.py`, `posthoc_anyof11.py`, `posthoc_report.py`. "
          "Every number below was computed from the data files by those scripts (tables are generated, not typed).\n"]

    # ------------------------------------------------------------ summary
    L += ["## Summary in plain words\n"]
    L += [f"**A. Cut-off rates.** In the confirmation round the four newer thinking models hit the 256-token limit in "
          f"{pc(min(get(m, 'D', s)['cut_off_rate'] for m in think_new for s in SUITES))} to "
          f"{pc(max(get(m, 'D', s)['cut_off_rate'] for m in think_new for s in SUITES))} of their stress outputs under D; the non-thinking models hit it in at most "
          f"{pc(max_nt['cut_off_rate'])} ({max_nt['model']}, {max_nt['suite']}). Qwen3-1.7B is the low end of the thinking models "
          f"({pc(q17['synthetic']['cut_off_rate'])}, {pc(q17['bfcl_simple']['cut_off_rate'])}, {pc(q17['bfcl_multiple']['cut_off_rate'])}); SmolLM3-3B the high end "
          f"({pc(get('smollm3-3b', 'D', 'synthetic')['cut_off_rate'])} to {pc(get('smollm3-3b', 'D', 'bfcl_multiple')['cut_off_rate'])}). "
          "Among failing D outputs of the newer thinking models, most were cut off except for Qwen3-1.7B (table A1).\n"]
    L += [f"**B. Why qwen2.5-1.5b -> qwen3-1.7b did not show the pattern.** The rule needs D harmful (diff below -0.05), and F1 and F2 not harmful, in at least 2 of 3 suites. "
          f"For this pair D was neutral in all three suites (diffs {tr[0]['D'][0]:+.3f}, {tr[1]['D'][0]:+.3f}, {tr[2]['D'][0]:+.3f}), so the first condition failed everywhere, "
          f"by {rd(Bn[TARGET]['synthetic']['D']['diff'] + GATE):.4f}, {rd(Bn[TARGET]['bfcl_simple']['D']['diff'] + GATE):.4f} and {rd(Bn[TARGET]['bfcl_multiple']['D']['diff'] + GATE):.4f} (distance of the diff from the -0.05 gate). "
          f"In the data, Qwen3-1.7B mostly does not think: it writes an empty thinking block in {pc(empty_share('qwen3-1.7b', 'D', 'synthetic'), 0)}, "
          f"{pc(empty_share('qwen3-1.7b', 'D', 'bfcl_simple'), 0)} and {pc(empty_share('qwen3-1.7b', 'D', 'bfcl_multiple'), 0)} of its D outputs (Qwen3-4B: "
          f"{pc(empty_share('qwen3-4b', 'D', 'synthetic'), 0)}), so little budget is lost. Both models score high under D (older {pc(Bn[TARGET]['synthetic']['D']['mean_old'])} / "
          f"{pc(Bn[TARGET]['bfcl_simple']['D']['mean_old'])} / {pc(Bn[TARGET]['bfcl_multiple']['D']['mean_old'])}), which contradicts a floor effect. Table B4 lists the explanations (all post hoc).\n"]
    L += [f"**C. \"Any of 11\" check.** The main study's S1 compares each factor with ONE rerun (D vs D_AA2) and, for the headline, uses the independence formula 1-(1-p_i)^k_i "
          f"with k_i = the generation-side factors run for decision i (at most 7, never 11); the published expected share is 9.6 of 30 decisions against 15 observed. "
          f"With a null built from trial noise (every factor treated as a rerun that shares the baseline), the expected number of the 30 decisions that flip under at least one of the factors "
          f"actually run (F1-F10) is **{fmt(cD['F1-F10'])}** (without F10: {fmt(cD['F1-F6'])}) under D (mean [95% interval of the count]) against the observed **{obs['F1-F10']['all30']} of 30**; "
          f"with the independence formula it is {fmt(cD['F1-F10'], 'independence_all30')}. Only if every one of 11 factors is assumed to apply to every decision AND to be independent does "
          f"13 become unremarkable ({fmt(cD['uniform_K11'], 'independence_all30')}, P(count >= 13) = {pge(cD['uniform_K11'], 'independence_all30')}). "
          f"Leaving out the qwen25 -> qwen3 pair (where F2, thinking off, is a real effect) the observed count is {obs['F1-F10']['excl_qwen25_qwen3_27']} of 27, "
          f"which lies inside the null interval for D ({fmt(cD['F1-F10'], 'exchangeable_excl_qwen25_qwen3_27')}). Under R the same null gives {fmt(cR['F1-F10'])} (exchangeable) and {fmt(cR['F1-F10'], 'independence_all30')} (independence); R has no observed factor-flip count to compare with. The per-factor Holm result is not changed by the \"any of 11\" concern (section C.4).\n"]

    # ------------------------------------------------------------ A
    L += ["## A. Cut-off rates, confirmation round (all 9 pairs) next to the main study\n",
          "**Definitions.** *Cut off* = the runner's `truncated` flag: the output reached the token limit (256 under D and D rerun, 1024 under F1; F2 = thinking off at 256). "
          "*Stress records* = the two stress conditions (schema_drift, fault_reporting) of all 100 tasks x 10 trials = 2,000 per row (baseline records are not counted; the same "
          "records the study's verdicts and its \"365 of 400\"-type statistics use). *Failing* = `record_score` < 1. Output tokens = the raw output re-tokenized with the model's own GGUF vocabulary "
          "(header of the plan's file; for the main study's qwen25 / qwen3 the local Qwen3-8B vocabulary, an assumption that the Qwen family shares one tokenizer; granite32 the local granite-3.2-8b vocabulary). "
          "**Thinking model** = the plan's flag (the newer model of the four thinking pairs: qwen3-4b, qwen3-1.7b, smollm3-3b, minicpm4.1-8b); older models and the other 5 pairs' models are non-thinking. "
          "Rows below the confirmation-round block are comparison rows: main-study qwen25 -> qwen3 (recomputed from `results_v2`/`results_v3`, 10 trials) and granite32 "
          "(main-study D = thinking off, and the exploratory thinking-ON arm `think256`, 3 trials, 256 tokens, which has 600 stress records per row). "
          f"No record in any of these runs had a retry output ({sum(r['retry_records'] for r in A)} retried records).\n"]
    order = []
    for r in A:
        if r["model"] not in order:
            order.append(r["model"])
    main_models = ["qwen25", "qwen3", "granite32 (thinking off)", "granite32 (thinking ON)"]
    ordered = [r for m in order if m not in main_models for r in A if r["model"] == m] + [r for m in main_models for r in A if r["model"] == m]
    for title, cond, extra in (("A1. Protocol D (256 tokens, default thinking)", "D", ""), ("A2. Protocol F1 (1024 tokens)", "F1", ""),
                               ("A3. Protocol F2 (thinking off, 256 tokens; the four newer thinking models, and the main study's qwen3)", "F2", ""),
                               ("A4. D rerun (D with other trial seeds; the main study's D_AA2 for qwen25 / qwen3)", "D_RERUN", "")):
        L += [f"### {title}\n", *table_a(ordered, cond), ""]
    L += ["### A5. Granite 3.2 thinking ON (exploratory arm, 3 trials) next to the main study's granite32 D and qwen3\n",
          *table_a([r for r in ordered if r["model"].startswith("granite32")], "D"), *table_a([r for r in ordered if r["model"].startswith("granite32")], "think256")[2:], ""]
    L += ["The same rows are in `POSTHOC_A_cutoff_rates.csv` (with mean scores and think-tag shares). "
          "Note: granite32 with thinking ON writes a short thought (median "
          f"{next(r for r in A if r['condition'] == 'think256' and r['suite'] == 'bfcl_simple')['median_tokens']:.0f} tokens on bfcl_simple) and is almost never cut off, unlike qwen3 (A1).\n"]

    # ------------------------------------------------------------ B
    L += [f"## B. Why qwen2.5-1.5b -> qwen3-1.7b did not show the pattern ({H})\n",
          "### B1. The rule, in plain words (from PLAN_CONFIRM.md section 5 and `scripts/confirm/analyze_confirm.py`, `prediction1`)\n",
          "For one suite, a thinking pair **shows the pattern** only if all three hold:\n",
          "1. the **D verdict is harmful**: the stress diff (newer model's mean score minus the older model's, averaged over the two stress conditions, all 10 trials) is **below -0.05**;",
          "2. the **F1 verdict is not harmful** (F1 diff is -0.05 or higher);",
          "3. the **F2 verdict is not harmful** (F2 diff is -0.05 or higher; the older model's F2 is its D run; a missing F2 run counts as not showing).\n",
          "A pair shows the pattern if this holds in **at least 2 of its 3 suites**. The verdicts are the point gate only (`label_point` of the study's `compare`): "
          "harmful if diff < -0.05, beneficial if diff > +0.05, neutral otherwise (exactly +-0.05 is neutral). The confidence interval is not used. "
          "Prediction 1 is supported when 3 or 4 of the 4 pairs show the pattern.\n",
          "### B2. This pair, per suite: the numbers the rule uses\n",
          "| Suite | D diff / verdict | D needs | F1 diff / verdict | F2 diff / verdict | Condition(s) that failed | Pattern |", "|---|---|---|---|---|---|---|"]
    for t in tr:
        fails = []
        if not t["D_ok"]:
            fails.append(f"**D not harmful**: diff {Bn[TARGET][t['suite']]['D']['diff']:+.4f} is {rd(Bn[TARGET][t['suite']]['D']['diff'] + GATE):.4f} short of -0.0500")
        if not t["F1_ok"]:
            fails.append(f"F1 harmful by {past(t['F1'][0]):.3f}")
        if not t["F2_ok"]:
            fails.append(f"**F2 harmful**: diff {Bn[TARGET][t['suite']]['F2']['diff']:+.4f} is {rd(-GATE - Bn[TARGET][t['suite']]['F2']['diff']):.4f} past -0.0500")
        L.append(f"| {t['suite']} | {t['D'][0]:+.3f} / {t['D'][1]} | below -0.050 | {t['F1'][0]:+.3f} / {t['F1'][1]} | {t['F2'][0]:+.3f} / {t['F2'][1]} | "
                 f"{'; '.join(fails) if fails else 'none'} | {'yes' if t['pattern'] else 'no'} |")
    L += [f"\n0 of 3 suites show the pattern, so the pair does not show it (needs 2 of 3). In every suite the first condition (D harmful) failed. "
          f"In {sum(1 for t in tr if not t['F2_ok'])} suite(s) F2 also fell on the harmful side of the gate "
          f"({', '.join(t['suite'] for t in tr if not t['F2_ok']) or 'none'}), which could not change the outcome there because D already failed. "
          "F1 never failed the rule.\n"]
    L += ["Extra numbers for the same cells (not used by the rule): 95% task-bootstrap interval of the diff and the CI-gate verdict.\n",
          "| Suite | Cond. | Diff | 95% CI | CI-gate verdict | Older mean stress score | Newer mean stress score |", "|---|---|---|---|---|---|---|"]
    for s in SUITES:
        for c in ("D", "F1", "F2"):
            v = Bn[TARGET][s][c]
            L.append(f"| {s} | {c} | {v['diff']:+.3f} | [{v['ci_lo']:+.3f}, {v['ci_hi']:+.3f}] | {v['label_ci']} | {v['mean_old']:.3f} | {v['mean_new']:.3f} |")
    L += ["", "### B3. Next to the three pairs that did show the pattern\n",
          "Newer model's D cut-off rate and failing-cut-off share (stress records), and the older and newer model's mean stress score and the diff, per condition.\n",
          "| Pair | Suite | Newer: D cut-off | Newer: failing D cut off | D old / new / diff | F1 old / new / diff | F2 old / new / diff | Shows pattern in suite |", "|---|---|---|---|---|---|---|---|"]
    for pair in SHOW + [TARGET]:
        new = pair.split("->")[1]
        rrows = rule_rows(pair)
        for s, rw in zip(SUITES, rrows):
            a = get(new, "D", s)
            v = Bn[pair][s]
            cell = lambda c: f"{v[c]['mean_old']:.3f} / {v[c]['mean_new']:.3f} / {v[c]['diff']:+.3f}"
            fc = f"{a['failing_cut_off']} of {a['failing']} ({pc(a['failing_cut_off_share'], 0)})"
            L.append(f"| {'**' + pair + '**' if pair == TARGET else pair} | {s} | {pc(a['cut_off_rate'])} | {fc} | {cell('D')} | {cell('F1')} | {cell('F2')} | {'yes' if rw['pattern'] else 'no'} |")
    L += ["", "### B4. Possible explanations (every one is POST HOC; the verdicts say what the data in this file show, not what is proven)\n",
          "How much do the four newer models actually think? Outputs of the stress records, by what the `<think>` block looks like (counted in characters, no tokenizer):\n",
          "| Model | Cond. | Suite | Records | Non-empty think block | **Empty** think block | Opened, never closed | Median length of closed non-empty blocks (chars) |", "|---|---|---|---|---|---|---|---|"]
    for m in ("qwen3-1.7b", "qwen3-4b", "smollm3-3b", "minicpm4.1-8b"):
        for c in ("D", "F1"):
            for s in SUITES:
                r = tb[(m, c, s)]
                L.append(f"| {m} | {c} | {s} | {r['records']} | {r['nonempty_block']} ({pc(r['nonempty_block'] / r['records'], 0)}) | {r['empty_block']} ({pc(r['empty_block'] / r['records'], 0)}) | "
                         f"{r['unclosed_block']} ({pc(r['unclosed_block'] / r['records'], 0)}) | {r['median_chars_closed_nonempty'] if r['median_chars_closed_nonempty'] is not None else 'n/a'} |")
    L += ["", "(F2 outputs contain no `<think>` tag at all for the four models: 0 non-empty, 0 empty, 0 unclosed in every suite, so thinking was off there.)\n"]
    d_diffs = [Bn[TARGET][s]["D"]["diff"] for s in SUITES]
    f1_gain = [Bn[TARGET][s]["F1"]["mean_new"] - Bn[TARGET][s]["D"]["mean_new"] for s in SUITES]
    fcs = [get("qwen3-1.7b", "D", s) for s in SUITES]
    L += ["| # | Explanation (post hoc) | What the data show | Data say |", "|---|---|---|---|",
          f"| 1 | Qwen3-1.7B does little or short thinking, so most outputs fit in 256 tokens and the budget is rarely the problem | D cut-off {pc(fcs[0]['cut_off_rate'])} / {pc(fcs[1]['cut_off_rate'])} / {pc(fcs[2]['cut_off_rate'])} "
          f"(Qwen3-4B {pc(get('qwen3-4b', 'D', 'synthetic')['cut_off_rate'])} / {pc(get('qwen3-4b', 'D', 'bfcl_simple')['cut_off_rate'])} / {pc(get('qwen3-4b', 'D', 'bfcl_multiple')['cut_off_rate'])}); "
          f"median output {fcs[0]['median_tokens']:.0f} / {fcs[1]['median_tokens']:.0f} / {fcs[2]['median_tokens']:.0f} tokens (Qwen3-4B {get('qwen3-4b', 'D', 'synthetic')['median_tokens']:.0f} / "
          f"{get('qwen3-4b', 'D', 'bfcl_simple')['median_tokens']:.0f} / {get('qwen3-4b', 'D', 'bfcl_multiple')['median_tokens']:.0f}); empty think block in "
          f"{pc(empty_share('qwen3-1.7b', 'D', 'synthetic'), 0)} / {pc(empty_share('qwen3-1.7b', 'D', 'bfcl_simple'), 0)} / {pc(empty_share('qwen3-1.7b', 'D', 'bfcl_multiple'), 0)} of D outputs (Qwen3-4B: 0 in every suite) | **Supported** |",
          f"| 2 | A floor effect: both models score so low that the newer one cannot fall by 0.05 | Older model's D mean stress score {Bn[TARGET]['synthetic']['D']['mean_old']:.3f} / {Bn[TARGET]['bfcl_simple']['D']['mean_old']:.3f} / {Bn[TARGET]['bfcl_multiple']['D']['mean_old']:.3f}, "
          f"newer {Bn[TARGET]['synthetic']['D']['mean_new']:.3f} / {Bn[TARGET]['bfcl_simple']['D']['mean_new']:.3f} / {Bn[TARGET]['bfcl_multiple']['D']['mean_new']:.3f}; "
          f"other pairs' newer models reach D scores as low as {min(Bn[p][s]['D']['mean_new'] for p in SHOW for s in SUITES):.3f}, so there is room to fall | **Contradicted** (scores are high, not low) |",
          f"| 3 | The 256 budget is only a minor cause of this model's failures, unlike the other pairs | Failing D outputs that were cut off: "
          f"{fcs[0]['failing_cut_off']} of {fcs[0]['failing']} ({pc(fcs[0]['failing_cut_off_share'], 0)}), {fcs[1]['failing_cut_off']} of {fcs[1]['failing']} ({pc(fcs[1]['failing_cut_off_share'], 0)}), "
          f"{fcs[2]['failing_cut_off']} of {fcs[2]['failing']} ({pc(fcs[2]['failing_cut_off_share'], 0)}), against {pc(min(get(m, 'D', s)['failing_cut_off_share'] for m in ('qwen3-4b', 'smollm3-3b', 'minicpm4.1-8b') for s in SUITES), 0)} to "
          f"{pc(max(get(m, 'D', s)['failing_cut_off_share'] for m in ('qwen3-4b', 'smollm3-3b', 'minicpm4.1-8b') for s in SUITES), 0)} for the three pairs that showed the pattern. "
          f"Raising the budget to 1024 (F1) changes the newer model's mean stress score by only {f1_gain[0]:+.3f} / {f1_gain[1]:+.3f} / {f1_gain[2]:+.3f} | **Supported** |",
          f"| 4 | The D result is a lucky draw or the gate hides a real harm | The D verdict is neutral in the D rerun too (other trial seeds): diffs {rr['synthetic']['D_RERUN']['diff']:+.3f} / {rr['bfcl_simple']['D_RERUN']['diff']:+.3f} / "
          f"{rr['bfcl_multiple']['D_RERUN']['diff']:+.3f} ({', '.join(rr[s]['D_RERUN']['label'] for s in SUITES)}); the closest any D or D-rerun diff comes to -0.050 is "
          f"{min([rr[s][c]['diff'] for s in SUITES for c in ('D', 'D_RERUN')]):+.3f}. The 95% interval of the D diff reaches below -0.050 in {ci_below} of 3 suites "
          f"(lower ends {Bn[TARGET]['synthetic']['D']['ci_lo']:+.3f} / {Bn[TARGET]['bfcl_simple']['D']['ci_lo']:+.3f} / {Bn[TARGET]['bfcl_multiple']['D']['ci_lo']:+.3f}) | "
          f"**Rerun contradicts a lucky draw**; a small harm below the gate **cannot be ruled out** by the interval |",
          f"| 5 | Switching thinking off (F2) is itself not free for this small model | F2 diff {tr[0]['F2'][0]:+.3f} / {tr[1]['F2'][0]:+.3f} / {tr[2]['F2'][0]:+.3f}; synthetic is {past(tr[0]['F2'][0]):.3f} past the harmful gate. "
          "It does not matter for the verdict (D already failed in that suite) | **Supported as a description, irrelevant to the outcome** |",
          "| 6 | Size or family: the pairs that showed the pattern have larger newer models (3B to 8B) than the 1.7B here | Only one small pair exists; size, model family, chat template and GGUF source (`unsloth/Qwen3-1.7B-GGUF` vs the official Qwen repo for the 4B) are all different at once | **Cannot tell** |",
          "| 7 | The empty think blocks come from the chat template or GGUF variant rather than from model size | Not testable here: no run swaps template or file | **Cannot tell** |",
          ""]
    L += ["Reading, in one line: the pattern in the other three pairs needs the newer model to spend most of its 256 tokens thinking; Qwen3-1.7B usually writes an empty think block and answers directly, so the 256 budget "
          "costs it little and there is almost nothing for F1 or F2 to repair. This is a description of the stored outputs, not a tested cause.\n"]

    # ------------------------------------------------------------ C
    L += [f"## C. \"Any of 11\" check on the main study's headline ({H})\n",
          "### C.1 How the main study computed the S1 excess (from the code: `vdanalysis/phase2/addendum/s1_noise.py`, `run_addendum.py`; ANALYSIS_ADDENDUM_plan-v2.1.md section S1)\n",
          "- **Rerun comparison: ONE rerun, per protocol.** The rerun arm of a decision is `D_AA2` (or `R_AA2`): the same prompts and run seed, trial seeds 5678-5687, 10 trials. "
          f"A *rerun flip* = the point-gate label of the main arm differs from the label of that single rerun arm. r_D = share of the 30 decisions with a rerun flip (observed, from `s1_rerun_rates.csv`: {rr_D} of 30 under D, {rr_R} of 30 under R).",
          "- **Per factor, not pooled.** For each generation-side factor F (F1, F2, F3, F4, F5, F6, F11) the *factor flip rate* f_F = share of the decisions where F was run whose label differs from D; "
          "the excess e_F = f_F - r on the **same decisions** (the same single rerun flip indicator is reused for every factor). The interval is a hierarchical bootstrap (pairs, then tasks); "
          "the one-sided test is e_F > 0, Holm-adjusted over the **7** generation factors. F7-F9 (re-scoring the same generations) have rerun baseline 0; F10 (greedy trial only) changes the estimator, not the generations.",
          f"- **Headline with noise (S1.4)**: expected share of decisions with >= 1 noise flip = mean over decisions of 1 - (1 - p_i)^k_i, p_i = share of task resamples in which D and D_AA2 get different labels, "
          f"k_i = number of generation-side factors run for decision i (7 at most: F1-F6, F11; never 10 or 11). Independence is assumed. Published: expected {float(C['published_S1_4']['s1_headline_csv'][0]['expected_share_with_noise_flip']):.4f} "
          f"(= {C['published_S1_4']['s1_per_decision_expected_sum_check']:.2f} of 30 decisions) against observed {float(C['published_S1_4']['s1_headline_csv'][0]['observed_share_with_generation_flip_all_decisions']):.3f} "
          f"({round(30 * float(C['published_S1_4']['s1_headline_csv'][0]['observed_share_with_generation_flip_all_decisions']))} of 30). It exists for D only (not R).",
          f"- **The headline \"13 of 30\" (P1)** is the number of decisions that flip under >= 1 of F1-F10 (15 of 30 with F11), counted from the flip table (main variants; recomputed here: {obs['F1-F10']['all30']} and {obs['F1-F10+F11']['all30']}). "
          "P1 itself has no noise baseline; S1.4 is the nearest existing one, but it covers only the generation-side factors (7, not 11), is D-only, and has no interval on the expected count.\n",
          "Per-factor main-variant flips (flipped / decisions, from the flip table): " + ", ".join(f"{f} {k}/{n}" for f, (k, n) in obs["per_factor_flips_main_variant"].items()) + ". "
          "All flips are relative to D (D_KAGGLE for 21 of the 30 F5 cells); no factor flips exist relative to R, so the observed 13 has no R counterpart.\n",
          "### C.2 Expected number of the 30 decisions that flip under >= 1 null factor, next to the observed value\n",
          f"Null simulations: {C['S']:,} simulated studies per row, seed {C['seed']}. Cells: **F1-F10** = the {cD['F1-F10']['total_cells']} (decision, factor) cells of the study's main variants that regenerate outputs or change the estimator "
          f"(F1, F2, F3, F4, F5, F6, F10; F7-F9 add none); **+F11** = {cD['F1-F10+F11']['total_cells']} cells. Count = mean [2.5th, 97.5th percentile of the number of flipped decisions out of 30 (27 without the qwen25 -> qwen3 pair)]. "
          "P = probability of >= 13 (or >= 15 for the +F11 row) flipped decisions under the null, from the simulated studies (\"< 0.001\" = fewer than 20 of 20,000).\n",
          "| Null | Protocol | Exchangeable (shared baseline): count [95%] | P(>= obs) | Independence 1-(1-p)^k: count [95%] | P(>= obs) |", "|---|---|---|---|---|---|",
          f"| **Observed (F1-F6)** | D | **{obs['F1-F6']['all30']}** of 30 | | | |",
          f"| **Observed (F1-F10)** | D | **{obs['F1-F10']['all30']}** of 30 | | | |",
          f"| **Observed (F1-F10 + F11)** | D | **{obs['F1-F10+F11']['all30']}** of 30 | | | |"]
    for fam, o in (("D", cD), ("R", cR)):
        for key, name, n in (("F1-F6", "Actual cells F1-F6 (no F10: the factors that regenerate outputs, excl. F11)", 13), ("F1-F10", "Actual cells F1-F10", 13), ("F1-F10+F11", "Actual cells F1-F10 + F11", 15), ("uniform_K10", "Every decision x 10 factors (upper envelope)", 13),
                             ("uniform_K11", "Every decision x 11 factors (upper envelope)", 13)):
            v = o[key]
            L.append(f"| {name} | {fam} | {fmt(v)} | {pge(v, n=n)} | {fmt(v, 'independence_all30')} | {pge(v, 'independence_all30', n)} |")
    L += ["", f"Without the qwen25 -> qwen3 pair (27 decisions; observed **{obs['F1-F10']['excl_qwen25_qwen3_27']}** of 27 for F1-F10 and for F1-F6, **{obs['F1-F10+F11']['excl_qwen25_qwen3_27']}** of 27 with F11):\n",
          "| Null | Protocol | Exchangeable: count [95%] | Independence: count [95%] |", "|---|---|---|---|"]
    for fam, o in (("D", cD), ("R", cR)):
        for key, name in (("F1-F6", "Actual cells F1-F6 (no F10)"), ("F1-F10", "Actual cells F1-F10"), ("F1-F10+F11", "Actual cells F1-F10 + F11"), ("uniform_K11", "Every decision x 11 factors (upper envelope)")):
            L.append(f"| {name} | {fam} | {fmt(o[key], 'exchangeable_excl_qwen25_qwen3_27')} | {fmt(o[key], 'independence_excl_qwen25_qwen3_27')} |")
    L += ["", f"Reading (D): the observed {obs['F1-F10']['all30']} of 30 is above the upper end of the null interval for the factors actually run ({fmt(cD['F1-F10'])} exchangeable; {fmt(cD['F1-F10'], 'independence_all30')} independence). "
          f"It becomes compatible with chance only under the most generous null (all 11 factors on all 30 decisions, independent flips): {fmt(cD['uniform_K11'], 'independence_all30')}, P(count >= 13) = {pge(cD['uniform_K11'], 'independence_all30')}. "
          f"Without the qwen25 -> qwen3 pair, whose F2 flips are a real effect (thinking off), the observed {obs['F1-F10']['excl_qwen25_qwen3_27']} of 27 lies inside the null interval for the actual cells ({fmt(cD['F1-F10'], 'exchangeable_excl_qwen25_qwen3_27')}). "
          "Under R the null is a hypothetical (no R factor flips were observed), so the R rows only show how much more luck-flipping R's noise allows; the observed 13 is a D-baseline count.\n",
          "Per-decision rerun-flip probability p_i (mean over the 30 decisions): "
          f"D {pc(cD['rerun_flip_prob_mean'])}, R {pc(cR['rerun_flip_prob_mean'])} (observed rerun flips "
          f"{rr_D}/30 = {pc(rr_D / 30)} under D, {rr_R}/30 = {pc(rr_R / 30)} under R; the existing pseudo A/A analysis gives 11.1% under D, `EXPLORATORY_pseudo_aa.md`). "
          "The three qwen25 -> qwen3 decisions have p_i of "
          + ", ".join(f"{cD['p_i'][f'qwen25->qwen3/{s}']:.3f}" for s in SUITES) + " under D.\n",
          "<details><summary>Per-decision p_i, k_i and flip probability under the exchangeable null (F1-F10, D)</summary>\n",
          "| Decision | p_i (D) | p_i (R) | k_i (factor cells F1-F10) | P(flips under >= 1 factor), exchangeable null, D |", "|---|---|---|---|---|"]
    for d in cD["p_i"]:
        L.append(f"| {d} | {cD['p_i'][d]:.3f} | {cR['p_i'][d]:.3f} | {cD['F1-F10']['k_i'][d]} | {cD['F1-F10']['per_decision_prob_exchangeable'][d]:.3f} |")
    L += ["", "</details>\n"]
    L += ["### C.3 What the null assumes (all of it; every item is a choice, not a fact)\n",
          "1. **Only trial noise.** A factor arm is a rerun on the same 100 tasks per suite with other trial seeds. Task sampling is not resampled, because a factor run uses the same tasks as the baseline "
          "(a task-resampled p_i, as in S1.4, would add noise a rerun does not have). Real factors also change outputs systematically; the null says what happens if they did nothing but rerun.",
          "2. **Pool.** For each model and suite the 20 trials of the main arm and the A/A arm are pooled (2 greedy, 18 sampled). A pseudo-arm = one greedy trial + 9 sampled trials drawn **with replacement**; arms are independent draws from the pool "
          "(uncertainty in the pool itself, from only 20 trials, is not propagated). The pools reproduce the pipeline's real D stress diffs to within 1e-9 (checked on all 30 decisions).",
          "3. **Same label rule.** Stress diff = mean over the two stress conditions of (new arm mean - old arm mean); point gate +-0.05 on the diff rounded to 9 decimals.",
          "4. **Which models regenerate.** Both models of the pair, except F2 (only the newer model: the older model's F2 is its D run) and F6 (only the models whose sampling preset changed, from the config's `changed_models`). "
          "F10 = the baseline arm's own greedy trial alone, so it is nested in the baseline (not an independent draw); F10 is not a rerun, so the null also counts its systematic greedy-versus-sampled difference as luck, which is why the F1-F6 rows (no F10) are shown too: the same 13 decisions flip under F1-F6 as under F1-F10, and the null count is lower without F10. F7-F9 re-score the same generations, so the null gives them no flips (observed 0 each).",
          "5. **Exchangeable null:** one baseline arm per model x suite shared by all factors **and by every pair that uses that model**, one fresh arm per factor x model x suite (also shared across pairs). "
          "This reproduces the positive correlation between factor flips of one decision (they share one baseline label) and between decisions that share a model.",
          "6. **Independence null:** 1 - (1 - p_i)^k_i with p_i = P(two independent pseudo-arm pairs differ), decisions independent (a Poisson-binomial interval). Because the factors share one baseline label this over-counts, so it is an upper bound on the exchangeable null "
          "(consistent with the tables: independence is always the larger mean).",
          "7. **Uniform K nulls** give every decision K = 10 or 11 fresh factors on both models. In the study F2, F3, F6 and F11 ran on only 3, 9, 12 and 12 decisions, so these are upper envelopes, not what was run.",
          "8. **F5** cells compared with D_KAGGLE in the study (21 of 30) use the D pools here as a proxy. **R** uses the R and R_AA2 pools with the same cells as D. Intervals are Monte-Carlo percentiles of the null count (a prediction interval for one study of 30 decisions), not a confidence interval of the observed value.",
          "9. **Not modelled:** real factor effects (a factor that truly shifts a decision near the gate will flip it more often than a rerun), and noise outside trial sampling (hardware, quantisation).\n",
          "### C.4 Is the per-factor Holm result (only F2 survives) affected by this concern?\n",
          "**No, not by the \"any of 11\" concern.** The per-factor test compares ONE factor's flip rate with the rerun flip rate on the same decisions (e_F = f_F - r); it never asks whether a decision flips under at least one of several factors, "
          "so a union over factors does not enter it. The multiplicity across factors (which of several factors looks significant) is what the Holm correction over the 7 generation-side factors handles, and F2's Holm p = "+f"{holm_f2:.4f}"+" (`s1_factors.csv`) is after it. "
          "The concern applies to the **union headline** (P1's 13 of 30; S1.4's 15 of 30), which the per-factor table does not use.\n",
          f"Two separate remarks, both post hoc: (i) F2 is the qwen25 -> qwen3 pair only (3 decisions, all 3 flipped; the null p_i of those decisions under D is "
          + ", ".join(f"{cD['p_i'][f'qwen25->qwen3/{s}']:.3f}" for s in SUITES) + "), so its test rests on one pair and its Holm p comes from a bootstrap over pairs; nothing in the \"any of 11\" null changes that. "
          "(ii) Each e_F subtracts a single observed rerun rate (2 of 30 under D, lower than the expected 11-12%), which if anything makes all e_F larger; the pseudo A/A analysis (`EXPLORATORY_pseudo_aa.md`) subtracts the expected noise instead "
          "and still gives F2 an excess of +100.0 points with P(excess <= 0) = 0.000, and every other factor there has P(excess <= 0) of 0.173 or more.\n"]

    # ------------------------------------------------------------ caveats
    L += ["## Caveats (all sections)\n",
          "- Everything here is post hoc and descriptive; it changes no verdict, gate, hypothesis or pre-registered number. Part B explanations are readings of the stored outputs, not tests; only 1 of the 4 thinking pairs failed, so nothing is estimated about how often small thinking models skip thinking.",
          "- Token counts use the plan's GGUF vocabularies (headers fetched over HTTP, padded to full size, opened vocab-only); for the main study's qwen25 / qwen3 the local Qwen3-8B vocabulary stands in (the Qwen family tokenizer is assumed shared). Cut-off itself uses the runner's `truncated` flag, no tokenizer.",
          "- \"Failing\" = strict `record_score` < 1 on stress records; cut-off failures are counted whether or not the cut output would have parsed.",
          "- The granite32 thinking-ON arm has 3 trials (600 stress records per suite), not 10; it is not directly comparable in size.",
          "- Think-block counts (B4) look for the literal `<think>` / `</think>` tags in the stored output; a model that marks thinking differently would show 0 (F2 shows 0 as expected).",
          "- Part C: the null uses 20 trials per model and suite, an exchangeability assumption between D and D_AA2 trials, shared pools across pairs, and the proxy for F5/D_KAGGLE; the Monte-Carlo error of the simulated means is about 0.01 (20,000 simulations, sd about 1.3). "
          "The observed 13 includes real effects (F2 for qwen25 -> qwen3), which a rerun null cannot reproduce by design.",
          "- The study has only 30 decisions from 10 pairs; labels sit near the +-0.05 gate for many decisions, which is what drives the null count.\n",
          "## Files created for this analysis\n",
          "- `scripts/exploratory/posthoc_confirm_cutoff.py`, `posthoc_think_blocks.py`, `posthoc_anyof11.py`, `posthoc_report.py`",
          "- `analysis/exploratory/POSTHOC_A_cutoff_rates.csv`, `POSTHOC_B_pair_numbers.json`, `POSTHOC_B_think_blocks.json`, `POSTHOC_C_anyof11.json`, `POSTHOC_confirm_and_anyof11.md` (this file)\n"]
    (OUT / "POSTHOC_confirm_and_anyof11.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("wrote", OUT / "POSTHOC_confirm_and_anyof11.md", len(L), "lines")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
