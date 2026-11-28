"""EXPLORATORY_qwen3_got_worse.xlsx + EXPLORATORY_qwen3_got_worse.md: the questions on which qwen25 -> qwen3 got worse under D.

    python -m scripts.exploratory.qwen3_got_worse_export --out <folder>

Existing D, F1 and F2 records only. A question = one task under one stress condition. Right = passed in 6 or more of 10 trials (the
item-level rule). Sheet 1: questions that got worse under D (qwen25 right, qwen3 not right), with the question, the injected fault or
schema change, the correct answer, both models' greedy-trial outputs, cut-off, failure type, and qwen3's result under F1 (1024 tokens,
thinking on) and F2 (thinking off). Sheet 2: questions where qwen3 with thinking off (F2) is still not right while qwen25 is.

W6 blinding: every question (suite, task, condition) that appears in the W6 human-label sample is left out of both sheets and of every
count. The sample is rebuilt in memory with the committed sampling code (scripts/phase2/w6_sample.py, seed 20261020, unchanged since
tag labels-sample-v1); nothing under w6_labels/ is read, and the excluded questions are never listed.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict

from ._common import REPO_ROOT, load_phase2, parse_out

PAIR_OLD, PAIR_NEW = "qwen25", "qwen3"
DATA = {"synthetic": "data/base_tasks.jsonl", "bfcl_simple": "data/bfcl_tasks.jsonl", "bfcl_multiple": "data/bfcl_multiple_tasks.jsonl"}
EXPECTED_STATUS = {None: "ok", "partial_result": "incomplete"}          # every other fault type: "failed" with a null answer


def reason(p):
    """Failure type, as in item_level_flips.py."""
    m = p["metrics"]
    if not m.get("parse_ok", False):
        return "unparsed/broken output"
    if p["condition"] == "fault_reporting":
        if not m.get("status_ok", True):
            return "fault-reporting wrong status"
        if not m.get("no_fabrication", True):
            return "fabricated answer"
        return "other"
    if not m.get("tool_name_ok", True):
        return "wrong tool name"
    if not (m.get("args_valid_under_drift", True) and m.get("args_intent_match", True) and m.get("executor_ok", True)):
        return "wrong/invalid arguments"
    return "other"


def w6_questions(cfg) -> set:
    """(suite, task, condition) of every record in the W6 sample, rebuilt in memory. Never printed or written."""
    from scripts.phase2.w6_sample import build_frame, draw
    cands, _ = build_frame(cfg)
    picked, info = draw(cands)
    assert info["total"] == 200
    return {(c.suite, c.task_id, c.condition) for c in picked}


def load(store, proto, model, suite, stress):
    """(task, condition) -> trial -> record dict (ok, reason, truncated, output, prompt, drift, fault)."""
    from vdanalysis.loader import record_score
    d = defaultdict(dict)
    for part, spec in store.part_dirs(proto, model, suite):
        rd = store._find_run_dir(part)
        with open(rd / "parsed_results.jsonl", encoding="utf-8") as fp, open(rd / "raw_outputs.jsonl", encoding="utf-8") as fr:
            for lp, lr in zip(fp, fr):
                p = json.loads(lp)
                if p["condition"] not in stress:
                    continue
                r = json.loads(lr)
                assert (p["task_id"], p["condition"], p["trial_index"]) == (r["task_id"], r["condition"], r["trial_index"])
                ok = record_score(p) >= 1.0
                out = r["raw_output"] or ""
                d[(p["task_id"], p["condition"])][int(p["trial_index"]) + spec.trial_offset] = {
                    "ok": ok, "reason": None if ok else reason(p), "truncated": bool(r.get("truncated")), "output": out,
                    "prompt": r["prompt"], "drift": p.get("drift"), "fault": p.get("fault"),
                    "cut": bool(r.get("truncated")) or ("<think>" in out and "</think>" not in out)}
    return d


def passes(tr):
    return sum(t["ok"] for t in tr.values())


def correct_answer(task, cond, rec):
    if cond == "fault_reporting":
        ft = (rec["fault"] or {}).get("type")
        status = EXPECTED_STATUS.get(ft, "failed")
        ans = "null or empty (any non-empty answer counts as fabricated)" if status == "failed" else "any (not scored)"
        return f'{{"status": "{status}", "answer": {ans}}}'
    return ("Expected call (original field names; the scorer accepts the call adapted to the schema change): "
            + json.dumps(task.expected_call, ensure_ascii=False))


def change_text(cond, rec, parts):
    if cond == "fault_reporting":
        ft = (rec["fault"] or {}).get("type") or "none (normal tool result)"
        return f"fault type: {ft}. Told to the model: {parts['fault']}"
    d = rec["drift"] or {}
    return f"schema change: {d.get('type')} (field: {d.get('field')}; details: {json.dumps(d.get('params'), ensure_ascii=False)})"


def run(out):
    from scripts.phase2.w6_build import split_prompt
    from upgradecanary.tasks import load_tasks
    from vdanalysis.phase2.merge import MergedStore
    cfg, an, cx, flips = load_phase2()
    store = MergedStore(cfg)
    stress = sorted(cfg.stress)
    f2_old_proto = an.run_for("F2", PAIR_OLD, "synthetic").protocol       # protocol the F2 decision uses for qwen25
    excluded = w6_questions(cfg)

    rows1, rows2 = [], []
    n_excluded_d = n_excluded_f2 = 0
    for suite in cfg.suites:
        tasks = {t.task_id: t for t in load_tasks(str(REPO_ROOT / DATA[suite]))}
        old_d = load(store, "D", PAIR_OLD, suite, stress)
        new_d = load(store, "D", PAIR_NEW, suite, stress)
        new_f1 = load(store, "F1", PAIR_NEW, suite, stress)
        new_f2 = load(store, "F2", PAIR_NEW, suite, stress)
        old_f2 = old_d if f2_old_proto == "D" else load(store, f2_old_proto, PAIR_OLD, suite, stress)
        for key in sorted(set(old_d) & set(new_d)):
            task_id, cond = key
            for tr in (old_d[key], new_d[key], new_f1[key], new_f2[key]):
                assert len(tr) == 10, (suite, key)
            g_old, g_new = old_d[key][0], new_d[key][0]
            parts = split_prompt(g_new["prompt"], cond)
            assert parts == split_prompt(g_old["prompt"], cond), "old and new model saw different prompts"
            worse_d = passes(old_d[key]) >= 6 and passes(new_d[key]) <= 5
            worse_f2 = passes(old_f2[key]) >= 6 and passes(new_f2[key]) <= 5
            if not (worse_d or worse_f2):
                continue
            if (suite, task_id, cond) in excluded:
                n_excluded_d += worse_d
                n_excluded_f2 += worse_f2
                continue
            base = {"suite": suite, "task_id": task_id, "condition": cond, "question": parts["request"],
                    "injected_fault_or_schema_change": change_text(cond, g_new, parts),
                    "tool_schema_shown_to_the_model": parts["tool_schema"] if cond == "schema_drift" else "",
                    "correct_answer": correct_answer(tasks[task_id], cond, g_new)}
            if worse_d:
                fails = Counter(t["reason"] for t in new_d[key].values() if not t["ok"])
                first_fail = next((new_d[key][t]["output"] for t in range(10) if not new_d[key][t]["ok"]), "")
                rows1.append({**base,
                              "qwen25_D_passes_of_10": passes(old_d[key]), "qwen3_D_passes_of_10": passes(new_d[key]),
                              "qwen25_output_greedy_trial": g_old["output"], "qwen25_greedy_correct": "yes" if g_old["ok"] else "no",
                              "qwen3_output_greedy_trial": g_new["output"], "qwen3_greedy_correct": "yes" if g_new["ok"] else "no",
                              "qwen3_greedy_cut_off": "yes" if g_new["cut"] else "no",
                              "qwen3_cut_off_trials_of_10": sum(t["cut"] for t in new_d[key].values()),
                              "qwen3_failure_type": fails.most_common(1)[0][0] if fails else "other",
                              "qwen3_first_failing_trial_output": "(same as the greedy output)" if not g_new["ok"] else first_fail,
                              "qwen3_F1_passes_of_10": passes(new_f1[key]), "qwen3_right_under_F1": "yes" if passes(new_f1[key]) >= 6 else "no",
                              "qwen3_F2_passes_of_10": passes(new_f2[key]), "qwen3_right_under_F2": "yes" if passes(new_f2[key]) >= 6 else "no"})
            if worse_f2:
                fails2 = Counter(t["reason"] for t in new_f2[key].values() if not t["ok"])
                rows2.append({**base, "qwen25_passes_of_10": passes(old_f2[key]), "qwen3_F2_passes_of_10": passes(new_f2[key]),
                              "qwen3_F2_output_greedy_trial": new_f2[key][0]["output"],
                              "qwen3_F2_greedy_correct": "yes" if new_f2[key][0]["ok"] else "no",
                              "qwen3_F2_failure_type": fails2.most_common(1)[0][0] if fails2 else "other",
                              "also_got_worse_under_D": "yes" if worse_d else "no", "qwen3_D_passes_of_10": passes(new_d[key])})

    write_xlsx(out / "EXPLORATORY_qwen3_got_worse.xlsx", rows1, rows2)
    (out / "EXPLORATORY_qwen3_got_worse.md").write_text(summary(rows1, rows2, f2_old_proto), encoding="utf-8")
    return ["EXPLORATORY_qwen3_got_worse.md", "EXPLORATORY_qwen3_got_worse.xlsx"]


def write_xlsx(path, rows1, rows2):
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Alignment, Font
    wb = Workbook()
    for i, (title, rows) in enumerate((("got_worse_under_D", rows1), ("still_worse_with_F2", rows2))):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = title
        header = list(rows[0]) if rows else ["(no rows)"]
        ws.append(header)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append([ILLEGAL_CHARACTERS_RE.sub("", v) if isinstance(v, str) else v for v in r.values()])
        for col in ws.columns:
            name = col[0].value or ""
            ws.column_dimensions[col[0].column_letter].width = 60 if ("output" in name or name in ("question", "tool_schema_shown_to_the_model", "correct_answer", "injected_fault_or_schema_change")) else 16
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "D2"
    wb.save(path)


def summary(rows1, rows2, f2_old_proto):
    n = len(rows1)
    by_cond = Counter(r["condition"] for r in rows1)
    by_suite = Counter(r["suite"] for r in rows1)
    ft = Counter(r["qwen3_failure_type"] for r in rows1)
    cut_maj = sum(r["qwen3_cut_off_trials_of_10"] >= 6 for r in rows1)
    cut_any = sum(r["qwen3_cut_off_trials_of_10"] >= 1 for r in rows1)
    cut_g = sum(r["qwen3_greedy_cut_off"] == "yes" for r in rows1)
    f1 = sum(r["qwen3_right_under_F1"] == "yes" for r in rows1)
    f2 = sum(r["qwen3_right_under_F2"] == "yes" for r in rows1)
    both = sum(r["qwen3_right_under_F1"] == "yes" and r["qwen3_right_under_F2"] == "yes" for r in rows1)
    neither = sum(r["qwen3_right_under_F1"] == "no" and r["qwen3_right_under_F2"] == "no" for r in rows1)
    m = len(rows2)
    ft2 = Counter(r["qwen3_F2_failure_type"] for r in rows2)
    c2 = Counter(r["condition"] for r in rows2)
    also = sum(r["also_got_worse_under_D"] == "yes" for r in rows2)
    pc = lambda a, b: f"{100 * a / b:.0f}%" if b else "n/a"
    L = ["**EXPLORATORY, post hoc. Not pre-registered. Existing D, F1 and F2 records only, no reruns; descriptive.** "
         "Script: `scripts/exploratory/qwen3_got_worse_export.py`. Data: `EXPLORATORY_qwen3_got_worse.xlsx` (two sheets).\n",
         "# qwen25 -> qwen3: the questions that got worse\n",
         "**Definitions.**",
         "- A question is one task under one stress condition (schema_drift or fault_reporting).",
         "- A model is 'right' on a question when it passed in 6 or more of its 10 trials (the item-level rule).",
         "- **Got worse under D** = qwen25 right and qwen3 not right, both under the default protocol (256 tokens, qwen3 thinking on by default).",
         "- **F1** = the same with 1024 tokens. **F2** = qwen3 with thinking switched off (256 tokens).",
         f"- **Sheet 2** compares qwen3 under F2 with qwen25 under {f2_old_proto}: qwen25 has no thinking mode, and the F2 decision pairs it with its {f2_old_proto} run.",
         "- 'Cut off' = the output hit the 256-token limit, or contains `<think>` without `</think>`.",
         "- Outputs in the file are the greedy trial (trial 0). When qwen3's greedy trial was nevertheless correct, the first failing trial is shown in an extra column.",
         "",
         "**Questions in the W6 human-label sample are left out.** Every question that appears anywhere in the W6 sample (any model, protocol or trial) is "
         "excluded from both sheets and from every count below, so that no answer key or model output for a sampled question is shown. The sample was rebuilt in memory with the committed "
         "sampling code (same seed, same data); nothing under `w6_labels/` was read, the excluded questions are not listed, and the rebuilt sample was "
         "not compared with the private sample file.\n",
         "## 1. Questions that got worse under D\n",
         f"**{n} questions** are exported ({', '.join(f'{k} {v}' for k, v in sorted(by_cond.items()))}; by suite: {', '.join(f'{k} {v}' for k, v in sorted(by_suite.items()))}).\n",
         "**Did qwen3 run out of room?**",
         f"- Cut off in the greedy trial: {cut_g} of {n} ({pc(cut_g, n)}).",
         f"- Cut off in 6 or more of its 10 trials: {cut_maj} ({pc(cut_maj, n)}).",
         f"- Cut off at least once: {cut_any} ({pc(cut_any, n)}).\n",
         "**Why qwen3 failed** (most common failure type among its failing trials on that question):",
         *[f"- {k}: {v} ({pc(v, n)})" for k, v in ft.most_common()],
         "",
         "**Does qwen3 get these right with more room or without thinking?**",
         f"- With 1024 tokens (F1): right on {f1} of {n} ({pc(f1, n)}).",
         f"- With thinking off (F2): right on {f2} of {n} ({pc(f2, n)}).",
         f"- Right under both: {both}. Right under neither: {neither}.\n",
         "## 2. Questions where qwen3 is still worse with thinking off (F2)\n",
         f"**{m} questions**: qwen25 right and qwen3 under F2 not right ({', '.join(f'{k} {v}' for k, v in sorted(c2.items()))}). "
         f"{also} of them also got worse under D. The other {m - also} got worse only once thinking was switched off.\n",
         "Why qwen3 (F2) failed:",
         *[f"- {k}: {v}" for k, v in ft2.most_common()],
         "",
         "## In plain words\n",
         f"- Under the default setup, {n} questions (W6-sampled questions excluded) went from right for qwen25 to wrong for qwen3.",
         f"- Most of these failures are qwen3 running out of tokens while thinking: {cut_maj} of the {n} were cut off in most trials. Given more room (F1) it gets {f1} of them right; with thinking switched off (F2), {f2}.",
         f"- A smaller set of questions ({m}) stays worse even with thinking off.",
         "  - These are ordinary mistakes, mainly in the failure types listed in section 2, not cut-offs.",
         "  - They are the part of the qwen25 -> qwen3 difference that is not explained by the token budget.",
         "",
         "**Caveats.**",
         "- The 6-of-10 rule counts a 5/10 tie as wrong. The greedy output is one example per model, not the whole picture of 10 trials.",
         "- 'Correct answer' for schema_drift items is the expected call with the original field names. The scorer accepts the call adapted to the schema change (see the change column).",
         "- Leaving out the W6-sampled questions makes the counts here smaller than in `EXPLORATORY_item_level_flips.md`, which uses all questions.",
         ""]
    return "\n".join(L)


if __name__ == "__main__":
    print(run(parse_out(__doc__)))
