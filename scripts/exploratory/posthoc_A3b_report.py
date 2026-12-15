"""POST HOC - not pre-registered. Builds analysis/exploratory/POSTHOC_A3b_template_dates.md from POSTHOC_A3b_template_dates.json."""
from __future__ import annotations
import json
from datetime import datetime
from ._common import parse_out


def table(head, rows):
    return "| " + " | ".join(head) + " |\n|" + "|".join("---" for _ in head) + "|\n" + "".join("| " + " | ".join(map(str, r)) + " |\n" for r in rows)


def hm(s):
    return datetime.fromisoformat(s).strftime("%b %d %H:%M")


def main():
    out = parse_out(__doc__)
    R = json.loads((out / "POSTHOC_A3b_template_dates.json").read_text(encoding="utf-8"))
    T = R["templates"]
    aff = [k for k, v in T.items() if v["inserts_date"]]
    conf_models = [k.split(":")[1] for k in T if k.startswith("confirm:") and k != "confirm:smollm3"]
    n_conf = len(conf_models)
    main_t = [k for k in T if k.startswith("main:")]
    # pair tables
    def pair_rows(name):
        p = R["pairs"][name]
        rows = []
        for s, x in p["suites"].items():
            rows.append([s, f"{x['D']['diff']:+.3f} {x['D']['label']}", f"{x['D_RERUN']['diff']:+.3f} {x['D_RERUN']['label']}",
                         f"{x['D']['greedy_diff']:+.3f} {x['D']['greedy_label']}", f"{x['D_RERUN']['greedy_diff']:+.3f} {x['D_RERUN']['greedy_label']}",
                         f"{100 * x['D']['cutoff_new']:.1f}% / {100 * x['D_RERUN']['cutoff_new']:.1f}%",
                         f"{100 * x['D']['cutoff_old']:.1f}% / {100 * x['D_RERUN']['cutoff_old']:.1f}%"])
        return table(["Suite", "D stress diff, verdict", "D_RERUN stress diff, verdict", "D greedy trial only", "D_RERUN greedy trial only",
                      "Cut-off rate of the NEW model, D / D_RERUN", "Cut-off rate of the OLD model, D / D_RERUN"], rows)
    differ = [(n, s, x) for n, p in R["pairs"].items() for s, x in p["suites"].items() if x["D"]["label"] != x["D_RERUN"]["label"]]
    total_ps = sum(len(p["suites"]) for p in R["pairs"].values())
    absd = {}
    for k, v in R["model_scores"].items():
        absd.setdefault(k.split("|")[0], []).append(abs(v["D"] - v["D_RERUN"]))
    aff_m = ("smollm3-3b", "granite-3.3-2b")
    mean = lambda xs: sum(xs) / len(xs)
    ms_rows = []
    for m in sorted(absd):
        vs = [R["model_scores"][f"{m}|{s}"] for s in ("synthetic", "bfcl_simple", "bfcl_multiple")]
        ms_rows.append([m + (" **(date in template)**" if m in aff_m else ""), " / ".join(f"{v['D']:.3f}->{v['D_RERUN']:.3f}" for v in vs), f"{mean(absd[m]):.3f}"])
    others = [x for m, xs in absd.items() if m not in aff_m for x in xs]
    # dates
    cd = R["confirm_dates"]
    date_rows = []
    for m in ("smollm2-1.7b", "smollm3-3b", "granite-3.2-2b", "granite-3.3-2b"):
        for c in ("D", "F1", "F2", "D_RERUN"):
            v = cd.get(f"{m}|{c}")
            if v:
                date_rows.append([m + (" (date)" if m in aff_m else ""), c, v["units"], hm(v["first_start_local"]), hm(v["last_finish_local"]),
                                  ", ".join(f"{d[5:]}: {n}" for d, n in v["units_per_start_day"].items() if n), v["units_crossing_local_midnight"]])
    gb = R["greedy_by_suite"]
    g_rows = [[k.split("|")[0], k.split("|")[1], hm(v["D"]["start_local"]), hm(v["D_RERUN"]["start_local"]),
               "same day" if v["D"]["start_local"][:10] == v["D_RERUN"]["start_local"][:10] else "different day", f"{v['identical']} of {v['n']} ({100 * v['identical'] / v['n']:.0f}%)"] for k, v in gb.items()]
    main_rows = [[m, f"{v['greedy_identical']} of {v['greedy_n']}", ", ".join(v["D_manifest_dates"]), ", ".join(v["D_AA2_manifest_dates"])] for m, v in R["main"].items()]
    sm = R["pairs"]["smollm2-1.7b->smollm3-3b"]["suites"]
    gr = R["pairs"]["granite-3.2-2b->granite-3.3-2b"]["suites"]
    same_harm = all(x["D_RERUN"]["label"] == "harmful" for x in sm.values())
    md = ("**POST HOC - not pre-registered. Exploratory follow-up to A3. Read only: GGUF headers, results_v2/results_v3/results_confirm; nothing rerun, no model run, no pre-registered file changed.**\n\n"
          "# A3b. Chat templates that insert the current date\n\n## Plain-English summary\n\n"
          f"1. **Which models.** Of the {n_conf} confirmation-round models, exactly two have a chat template that inserts today's date into the system prompt: **smollm3-3b** and **granite-3.3-2b** (`strftime_now`). smollm2-1.7b, granite-3.2-2b and the other {n_conf - 2} do not. "
          f"Of the main-study models, the {len(main_t)} whose GGUF is still on disk (granite-3.2-8b, Qwen3-8B, mistral v0.1, v0.2, v0.3) have no date in the template; for the other 11 the file is gone, so I rely on behaviour: in every one of the 16 main-study models the greedy trial is byte-identical between D and D_AA2 (runs made weeks apart), which a date in the prompt would break.\n"
          "2. **How it is filled.** llama-cpp-python's `strftime_now` is `datetime.now().strftime(f)`, the machine's local clock, evaluated every time a prompt is rendered, i.e. for every request. So the date is the day of the request, not of the run's start.\n"
          f"3. **smollm2 -> smollm3 (Prediction 1 pair).** The date does not drive the result. D_RERUN, made on a different day, gives "
          + ("**harmful in the same three suites**" if same_harm else "**a different pattern (see table)**") + f" (stress diffs D {', '.join(f'{x['D']['diff']:+.3f}' for x in sm.values())}; D_RERUN {', '.join(f'{x['D_RERUN']['diff']:+.3f}' for x in sm.values())}). "
          f"smollm3-3b's cut-off rate is {', '.join(f'{100 * x['D']['cutoff_new']:.0f}%' for x in sm.values())} under D and {', '.join(f'{100 * x['D_RERUN']['cutoff_new']:.0f}%' for x in sm.values())} under D_RERUN. "
          "But the date does change smollm3's individual outputs: only 7% of its greedy outputs are identical between the two days.\n"
          f"4. **granite 3.2 -> 3.3** is harmful in all three suites under both D and D_RERUN. Across all {total_ps} pair-suite verdicts of the round, **{len(differ)} differ between D and D_RERUN** (including every pair with an affected model).\n"
          "5. **Direct evidence that the date is what changes the outputs:** for granite-3.3-2b the one suite whose D and D_RERUN greedy runs happened on the same local day (bfcl_multiple, Dec 14) is 300 of 300 identical; the two suites run on different days are 68% and 74% identical. "
          "smollm2's template has no date. Old and new model of a pair did get different dates in the same condition, but only the new model's prompt contains one.\n\n"
          "Caveats: dates are the laptop's local time (India Standard Time, UTC+5:30); a date change is a prompt change, so D and D_RERUN differ in date and in seed at once, and F1/F2 add further date differences; "
          "the check shows the date does not change the verdicts here, not that the date effect is zero.\n\n---\n\n")
    md += "## 1. Templates that insert the date\n\n" + table(["GGUF", "Inserts the current date (`strftime_now`)", "Any other date/today word"],
          [[k, "**yes**" if v["inserts_date"] else "no", "yes" if v["mentions_date_words"] and not v["inserts_date"] else "no"] for k, v in sorted(T.items())])
    for k in aff:
        if k != "confirm:smollm3":
            md += f"\n`{k}` template excerpt around the call: `{T[k]['snippet'][:420]}`\n"
    md += ("\nThe date goes into the **system prompt**; the study's client renders the template itself for every request (`upgradecanary/model/llama_cpp_client.py:349-353`, native chat wrapping) "
           "through llama-cpp-python's `Jinja2ChatFormatter`, whose `strftime_now` is `datetime.now().strftime(f)` (`llama_cpp/llama_chat_format.py:238-239`, passed to the template at `280`). The study passes no `date_string` or similar override. "
           "Both templates give the date to the day only, so two requests differ only if they fall on different calendar days. "
           "`confirm:smollm3` is a second copy of the smollm3 header kept for vocabulary work; the confirmation models without a row above are covered by the table. "
           "Main-study models whose GGUF is no longer on disk (11 of 16) could not be read; see section 2b.\n\n")
    md += "## 2. Run dates\n\n### 2a. Confirmation round (local start/finish dates of the 30 units per condition; 3 suites x 10 trials)\n\n" + table(["Model", "Condition", "Units", "First start", "Last finish", "Units per start day", "Units crossing midnight"], date_rows)
    md += ("\nSo within one condition the date-template models' own requests span two days (granite-3.3-2b D: 18 units on Dec 13, 12 on Dec 14; smollm3-3b D_RERUN: 27 on Dec 11, 3 on Dec 12, one unit crossing midnight, so its requests inside that unit got two different dates). "
           "D and D_RERUN never share a day for smollm3-3b; for granite-3.3-2b they share Dec 14.\n\n")
    md += "### 2b. Main study (16 models): greedy trial D vs D_AA2, and the dates of the runs (run-manifest creation dates)\n\n" + table(["Model", "Greedy outputs identical (D vs D_AA2)", "D dates", "D_AA2 dates"], main_rows)
    md += "\nD is built from Phase 1 (Oct 4-5) and Phase 2 (Oct 19-21) parts, D_AA2 was run on Nov 6-8; the greedy trial 0 comes from different days than D_AA2's in every model and is identical in every record, so no main-study model is affected.\n\n"
    md += "## 3. smollm2-1.7b -> smollm3-3b (Prediction 1 pattern)\n\n" + pair_rows("smollm2-1.7b->smollm3-3b")
    md += ("\nStress diff = new minus old, mean of the schema_drift and fault_reporting differences, point gate +/-0.05, all 10 trials; 'greedy trial only' uses trial 0 alone (seed unused, so it isolates the day from the seed). "
           "Cut-off = share of the stress-condition outputs that hit the 256-token limit.\n\n")
    md += ("**Reading.** " + ("D_RERUN is harmful in the same suites as D, with diffs within about 0.025 of D's, and the cut-off rates are within about 3 points. The date does not drive the Prediction 1 result for this pair. "
           if same_harm else "D_RERUN differs from D; see the table. ") +
           "On the greedy trial alone the synthetic suite is neutral under both days (and bfcl_simple, bfcl_multiple harmful under both).\n\n")
    md += "## 4. granite-3.2-2b -> granite-3.3-2b, and every other pair\n\n" + pair_rows("granite-3.2-2b->granite-3.3-2b")
    md += f"\nVerdicts that differ between D and D_RERUN, over all {total_ps} pair-suites of the round (9 pairs x 3 suites): **{len(differ)}**" + ("." if not differ else ": " + "; ".join(f"{n} / {s}" for n, s, _ in differ) + ".") + "\n\n"
    md += "Per-model stress score (mean over stress conditions, all trials), D -> D_RERUN, for synthetic / bfcl_simple / bfcl_multiple, and the mean absolute change:\n\n" + table(["Model", "Score D -> D_RERUN per suite", "Mean absolute change"], ms_rows)
    md += (f"\nMean absolute change for the two date-template models: {mean([x for m in aff_m for x in absd[m]]):.3f}; for the other {n_conf - 2} models: {mean(others):.3f}. "
           "A date effect on scores would show as a larger change for the two models; it does not stand out from seed noise.\n\n")
    md += "### Greedy trial 0, same day vs different day (the two date-template models)\n\n" + table(["Model", "Suite", "D trial 0 started", "D_RERUN trial 0 started", "Local date", "Byte-identical outputs"], g_rows)
    md += ("\nOnly granite-3.3-2b has a same-day pair (bfcl_multiple): 100% identical. Every different-day pair differs in some outputs, 68-74% identical for granite and 5-8% for smollm3 (whose outputs are long, so one changed token early makes the rest differ). "
           "This supports the date explanation; it is still an inference, because the rendered prompt itself is not stored.\n\n")
    md += "## 5. Does smollm2's template insert the date? Different dates for old and new model?\n\n"
    md += ("No: the smollm2-1.7b header has no `strftime_now` (table in section 1). In D, smollm2 ran on Dec 9 and smollm3 on Dec 10, but only smollm3's prompt contains a date, so the two models were not compared under a shared date either way. "
           "granite-3.2-2b (no date) ran D on Dec 13 and granite-3.3-2b (date) on Dec 13-14. In the pre-registered comparison the new model's date therefore varies by condition and, for granite-3.3-2b D and smollm3-3b D_RERUN, within a condition.\n\n")
    md += ("## Files created\n\nScripts (`scripts/exploratory/`): `posthoc_A3b_template_dates.py`, `posthoc_A3b_report.py`.\n\nOutputs (`analysis/exploratory/`): `POSTHOC_A3b_template_dates.md`, `POSTHOC_A3b_template_dates.json`.\n")
    (out / "POSTHOC_A3b_template_dates.md").write_text(md, encoding="utf-8")
    print("wrote", len(md))


if __name__ == "__main__":
    main()
