"""POST HOC - not pre-registered. A3b: which chat templates insert the current date, when the affected runs were made, and whether
the date drives the confirmation results. Read only (GGUF headers, results_v2/v3, results_confirm); no model is run.

    python -m scripts.exploratory.posthoc_A3b_template_dates --out analysis/exploratory

Writes POSTHOC_A3b_template_dates.json (the report is built by posthoc_A3b_report.py).
"""

from __future__ import annotations

import json
import re
import struct
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from ._common import REPO_ROOT, parse_out

DATE_RE = re.compile(r"strftime_now|date_string|current_date|today", re.I)


def read_template(path: Path) -> str | None:
    """tokenizer.chat_template string from a GGUF header (first 64 MB)."""
    b = open(path, "rb").read(64 * 1024 * 1024)
    key = b"tokenizer.chat_template"
    i = b.find(struct.pack("<Q", len(key)) + key)
    if i < 0:
        return None
    j = i + 8 + len(key)
    typ, = struct.unpack("<I", b[j:j + 4])
    if typ != 8:
        return None
    n, = struct.unpack("<Q", b[j + 4:j + 12])
    return b[j + 12:j + 12 + n].decode("utf-8", "replace")


def snippet(t: str) -> str:
    m = re.search(r"strftime_now", t)
    if not m:
        return ""
    a = max(0, m.start() - 160)
    return t[a:m.end() + 220].replace("\n", "\\n")


def local(s: str) -> datetime:
    return datetime.fromisoformat(s).astimezone()


def main():
    out = parse_out(__doc__)
    sys.path.insert(0, str(REPO_ROOT))
    res = {"templates": {}, "tz": str(datetime.now().astimezone().tzinfo)}

    # ---- 1. templates: confirmation models (headers kept outside the repo), main-study models that are still on disk
    for f in sorted(Path("C:/kx/vocab").glob("*.gguf")):
        t = read_template(f)
        res["templates"][f"confirm:{f.stem}"] = {"has_template": t is not None, "inserts_date": bool(t and re.search(r"strftime_now", t)),
                                                 "mentions_date_words": bool(t and DATE_RE.search(t)), "snippet": snippet(t or "")}
    for f in sorted((REPO_ROOT / "models").rglob("*.gguf")):
        t = read_template(f)
        res["templates"][f"main:{f.name}"] = {"has_template": t is not None, "inserts_date": bool(t and re.search(r"strftime_now", t)),
                                              "mentions_date_words": bool(t and DATE_RE.search(t)), "snippet": snippet(t or "")}

    # ---- 2. run dates per model and condition, confirmation round
    root = REPO_ROOT / "results_confirm"
    dates = defaultdict(lambda: defaultdict(list))                 # (model, cond) -> [(start_local, finish_local, suite, trial)]
    for st in root.glob("*/*/*/t*/_status.json"):
        s = json.loads(st.read_text(encoding="utf-8"))
        if not s.get("completed"):
            continue
        dates[(s["model"], s["condition"])]["u"].append((local(s["started_utc"]), local(s["finished_utc"]), s["suite"], s["trial"]))
    res["confirm_dates"] = {}
    for (model, cond), d in sorted(dates.items()):
        u = d["u"]
        days = defaultdict(int)
        for a, b, _s, _t in u:
            days[a.date().isoformat()] += 1
            if b.date() != a.date():
                days[b.date().isoformat()] += 0                      # a unit that crosses local midnight
        crossing = sum(1 for a, b, _s, _t in u if a.date() != b.date())
        res["confirm_dates"][f"{model}|{cond}"] = {"units": len(u), "first_start_local": min(a for a, *_ in u).isoformat(), "last_finish_local": max(b for _a, b, *_ in u).isoformat(),
                                                   "units_per_start_day": dict(sorted(days.items())), "units_crossing_local_midnight": crossing}

    # ---- main study: dates of the parts of D and D_AA2 (run manifests), and greedy identity per model
    from .posthoc_A2_lenient import MainSrc
    from .posthoc_A3_seed_data import compare_maps, raw_map
    S = MainSrc()
    res["main"] = {}
    for model in S.models:
        row = {}
        for cond in ("D", "D_AA2"):
            ds, gn, gi = [], 0, 0
            for suite in S.suites:
                for d, off in S.parts(cond, model, suite):
                    mp = Path(d) / "run_manifest.json"
                    if mp.exists():
                        ds.append(json.loads(mp.read_text(encoding="utf-8"))["created_utc"][:10])
            row[f"{cond}_manifest_dates"] = sorted(set(ds))
        gn = gi = 0
        for suite in S.suites:
            D, AA = raw_map(S.parts("D", model, suite)), raw_map(S.parts("D_AA2", model, suite))
            c = compare_maps(D, AA, lambda k, t: k[2] == 0)
            gn += c["n"]
            gi += c["identical"]
        row["greedy_identical"], row["greedy_n"] = gi, gn
        res["main"][model] = row

    # ---- 3/4. verdicts and cut-off, D vs D_RERUN, every pair of the round
    from scripts.confirm.analyze_confirm import ConfirmSource, gate_cfg
    from scripts.confirm.plan_confirm import PAIRS, SUITES
    from vdanalysis.loader import record_score
    from vdanalysis.stats import compare
    from ._common import point_label
    cfg = gate_cfg()
    src = ConfirmSource()

    def stress_score(run, trials=None):
        v = [sc for k, (sc, _b) in run.keys.items() if k[1] in cfg.stress and (trials is None or k[4] in trials)]
        return sum(v) / len(v) if v else None

    def cutoff(model, cond, suite):
        n = t = 0
        for d in src.run_dirs(cond, model, suite):
            with open(Path(d) / "raw_outputs.jsonl", encoding="utf-8") as fr, open(Path(d) / "parsed_results.jsonl", encoding="utf-8") as fp:
                for lr, lp in zip(fr, fp):
                    r, p = json.loads(lr), json.loads(lp)
                    if p["condition"] in cfg.stress:
                        n += 1
                        t += bool(r.get("truncated"))
        return t / n if n else None

    res["pairs"] = {}
    for name, old, new, kind, _m in PAIRS:
        rows = {}
        for s in SUITES:
            r = {}
            for cond in ("D", "D_RERUN"):
                ro, rn = src.run(cond, old, s), src.run(cond, new, s)
                c = compare(ro, rn, cfg.stress, cfg.threshold, cfg.reps, cfg.seed, with_ci=False)
                g_o, g_n = stress_score(ro, {0}), stress_score(rn, {0})
                r[cond] = {"diff": c.diff, "label": point_label(c.diff), "mean_old": c.mean_old, "mean_new": c.mean_new,
                           "greedy_diff": g_n - g_o, "greedy_label": point_label(g_n - g_o), "greedy_mean_new": g_n,
                           "cutoff_new": cutoff(new, cond, s), "cutoff_old": cutoff(old, cond, s)}
            rows[s] = r
        res["pairs"][name] = {"old": old, "new": new, "kind": kind, "suites": rows}

    # ---- model-level D vs D_RERUN stress score (all 16 models): the same quantity with and without a date-dependent template
    res["model_scores"] = {}
    models = sorted({m for _n, o, w, *_ in PAIRS for m in (o, w)})
    for m in models:
        for s in SUITES:
            rD, rR = src.run("D", m, s), src.run("D_RERUN", m, s)
            res["model_scores"][f"{m}|{s}"] = {"D": stress_score(rD), "D_RERUN": stress_score(rR), "D_greedy": stress_score(rD, {0}), "D_RERUN_greedy": stress_score(rR, {0}),
                                               "D_sampled": stress_score(rD, set(range(1, 10))), "D_RERUN_sampled": stress_score(rR, set(range(1, 10)))}
    # ---- greedy trial 0 of D vs D_RERUN per suite for the two affected models: same local start date or not, and identity of the outputs
    from .posthoc_A2_lenient import ConfirmSrc
    from .posthoc_A3_seed_data import raw_map
    C = ConfirmSrc()
    res["greedy_by_suite"] = {}
    for model in ("smollm3-3b", "granite-3.3-2b"):
        for s in SUITES:
            D, R = raw_map(C.parts("D", model, s)), raw_map(C.parts("D_RERUN", model, s))
            n = sum(1 for k in D if k[2] == 0)
            same = sum(1 for k, (r, _) in D.items() if k[2] == 0 and r == R[k][0])
            st = {c: json.loads((REPO_ROOT / "results_confirm" / c / model / s / "t00" / "_status.json").read_text(encoding="utf-8")) for c in ("D", "D_RERUN")}
            res["greedy_by_suite"][f"{model}|{s}"] = {c: {"start_local": local(st[c]["started_utc"]).isoformat(), "finish_local": local(st[c]["finished_utc"]).isoformat()} for c in st} | {"identical": same, "n": n}
    (out / "POSTHOC_A3b_template_dates.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    print("templates with a date:", [k for k, v in res["templates"].items() if v["inserts_date"]])
    print("mentions date words only:", [k for k, v in res["templates"].items() if v["mentions_date_words"] and not v["inserts_date"]])


if __name__ == "__main__":
    main()
