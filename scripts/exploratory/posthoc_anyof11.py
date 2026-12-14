"""POST HOC — not pre-registered. Part C of analysis/exploratory/POSTHOC_confirm_and_anyof11.md: an "any of 11 reruns" null for the
main study's headline "13 of 30 decisions flip under at least one factor".

    python -m scripts.exploratory.posthoc_anyof11

Read only: results_v2 / results_v3 through the main study's own loaders (Phase2Analysis). Writes analysis/exploratory/POSTHOC_C_anyof11.json.

Question: if every factor were only a *rerun* (new trial seeds, same prompts, same tasks), how many of the 30 decisions would flip under
at least one of the factors by chance alone?

Null model (all assumptions are listed in the report, section C.3):
  * Trial pool. For each model x suite the main arm (D, 10 trials) and its A/A arm (D_AA2, 10 trials) are pooled: 20 trials per
    stress condition (2 greedy, 18 sampled). A pseudo-arm = one of the two greedy trials + 9 sampled trials drawn with replacement
    from the 18. Pseudo-arms are independent draws from the same pool, so every pseudo-arm has the same sampling process as the
    real arms (same run seed, same temperatures, other trial seeds: true by design).
  * A decision's stress diff from a pseudo-arm pair = mean over the two stress conditions of (new arm mean - old arm mean), all
    tasks; the label is the +-0.05 point gate on the diff rounded to 9 decimals (as in the study). Tasks are NOT resampled: a factor
    arm is run on the same 100 tasks, so only trial noise separates it from the baseline.
  * "exchangeable" null (the faithful one): per sim, one baseline pseudo-arm per model x suite, shared by all factors and by every
    pair that uses the model; one fresh pseudo-arm per factor x model x suite. A decision flips under >= 1 factor if any factor's label
    differs from the baseline label. Because all factors are compared with the SAME baseline label, their flips are positively
    correlated (a baseline that landed on a rare label makes every factor flip).
  * "independence" null (the S1.4 formula): 1 - (1 - p_i)^k_i, p_i = P(two independent pseudo-arms differ in label) for decision i,
    k_i = number of factors run for decision i. Treats the k_i flips as independent, which over-counts when they share one baseline.
  * Factors run per decision = the factor cells of the study's own main variants (flip table, `main` filter): F1, F2 (new model only),
    F3, F4, F5, F6 (changed models only), F10 (the baseline's own greedy trial alone; nested in the baseline) and, in a second
    set, F11. F7, F8, F9 re-score the SAME generations: no regeneration luck, so the null gives them zero flips (observed: 0).
  * F10 caveat: F10 is not a rerun. A greedy-only estimate differs from the 10-trial estimate systematically as well as by luck, so
    the null (which draws the greedy trial of the baseline arm) over-counts luck flips for F10. The set "F1-F6" leaves F10 out.
  * "uniform K" nulls: every decision gets K fresh factor arms for both models (K = 10 or 11), an upper envelope, since in the study
    F2, F3, F6 and F11 ran on only 3, 9, 12 and 12 decisions.
"""
from __future__ import annotations

import json
from collections import defaultdict

import numpy as np

from ._common import ADDENDUM_DIR, REPO_ROOT, SEED, point_code

OUT = REPO_ROOT / "analysis" / "exploratory"
S_SIM = 20_000
NULL_FACTORS = ("F1", "F2", "F3", "F4", "F5", "F6", "F10")     # F11 added in the second set
RESCORING = ("F7", "F8", "F9")


class Pool:
    def __init__(self, M, gi):
        self.M = M                                              # (20, n_stress) mean score per trial and stress condition
        self.gi = np.array(gi)                                  # the two greedy trials
        self.samp = np.array([i for i in range(len(M)) if i not in gi])   # the 18 sampled trials

    def arm(self, rng, S):
        g = rng.choice(self.gi, size=S)
        s = rng.choice(self.samp, size=(S, 9))
        return (self.M[g] + self.M[s].sum(axis=1)) / 10.0, g   # (S, n_stress), greedy index


def build_pools(an, cfg, fam):
    stress = list(cfg.stress)

    def trial_means(run_):
        s, n = defaultdict(float), defaultdict(int)
        for k, (score, _b) in run_.keys.items():
            if k[1] in stress:
                s[(k[4], k[1])] += score
                n[(k[4], k[1])] += 1
        trials = sorted({t for t, _ in s})
        return trials, np.array([[s[(t, c)] / n[(t, c)] for c in stress] for t in trials])

    models = sorted({m for p in cfg.pairs for m in (p["old"], p["new"])})
    pools = {}
    for model in models:
        for suite in cfg.suites:
            ra, rb = an.run_for(fam, model, suite), an.run_for(fam + "_AA2", model, suite)
            ta, Ma = trial_means(ra)
            tb, Mb = trial_means(rb)
            ga, gb = sorted(ra.greedy_trials()), sorted(rb.greedy_trials())
            assert len(ga) == 1 and len(gb) == 1 and len(ta) == 10 and len(tb) == 10
            pools[(model, suite)] = Pool(np.vstack([Ma, Mb]), [ta.index(ga[0]), 10 + tb.index(gb[0])])
            pools[(model, suite)].main_mean = Ma.mean(axis=0)        # the real 10-trial main arm (for the check against the pipeline)
            pools[(model, suite)].fam = fam
    return pools


def factor_cells(cfg, flips):
    """{(pair, suite): [(factor, set of models with a fresh arm)]} from the study's main-variant flip rows, and the observed flips."""
    from vdanalysis.aggregate import _variant_filters
    pairs = {cfg.pair_name(p): (p["old"], p["new"]) for p in cfg.pairs}
    cells, observed = defaultdict(list), defaultdict(dict)
    for f in cfg.factors:
        rows = [r for r in flips if r["factor"] == f]
        if not rows:
            continue
        keep = _variant_filters(cfg, f, rows)["main"]
        for r in rows:
            if not keep(r):
                continue
            old, new = pairs[r["pair"]]
            nc = r["n_models_changed"]
            if nc >= 2:
                fresh = {old, new}
            elif f == "F2":
                fresh = {new}
            elif f == "F6":
                ch = set(cfg.factors["F6"].get("changed_models", []))
                fresh = {m for m in (old, new) if m in ch}
                assert len(fresh) == nc, (r["pair"], fresh, nc)
            else:
                raise AssertionError(f"unhandled partial change {f} {r['pair']} {nc}")
            cells[(r["pair"], r["suite"])].append((f, fresh))
            observed[(r["pair"], r["suite"])][f] = bool(r["flipped"])
    return pairs, cells, observed


def simulate(cfg, pools, pairs, decisions, cells_of, S, seed):
    """cells_of: {decision: [(factor, fresh-model set), ...]} -> counts per sim and flip probability per decision."""
    rng = np.random.default_rng(seed)
    base, fac = {}, {}

    def baseline(m, s):
        if (m, s) not in base:
            base[(m, s)] = pools[(m, s)].arm(rng, S)
        return base[(m, s)]

    def factor_arm(f, m, s):
        if (f, m, s) not in fac:
            fac[(f, m, s)] = pools[(m, s)].arm(rng, S)[0]
        return fac[(f, m, s)]

    flip = np.zeros((S, len(decisions)), dtype=bool)
    for j, (pair, suite) in enumerate(decisions):
        old, new = pairs[pair]
        b_old, b_new = baseline(old, suite), baseline(new, suite)
        lab0 = point_code((b_new[0] - b_old[0]).mean(axis=1))
        for f, fresh in cells_of.get((pair, suite), []):
            if f in RESCORING:
                continue
            if f == "F10":
                a_old = pools[(old, suite)].M[b_old[1]]
                a_new = pools[(new, suite)].M[b_new[1]]
            else:
                a_old = factor_arm(f, old, suite) if old in fresh else b_old[0]
                a_new = factor_arm(f, new, suite) if new in fresh else b_new[0]
            flip[:, j] |= point_code((a_new - a_old).mean(axis=1)) != lab0
    return flip


def pair_flip_prob(cfg, pools, pairs, decisions, S, seed):
    """p_i: P(two independent pseudo-arm pairs get different labels) per decision."""
    rng = np.random.default_rng(seed)
    out = []
    for pair, suite in decisions:
        old, new = pairs[pair]
        d = []
        for _ in range(2):
            d.append(point_code((pools[(new, suite)].arm(rng, S)[0] - pools[(old, suite)].arm(rng, S)[0]).mean(axis=1)))
        out.append(float((d[0] != d[1]).mean()))
    return np.array(out)


def poisson_binomial(p):
    pmf = np.array([1.0])
    for x in p:
        pmf = np.convolve(pmf, [1 - x, x])
    return pmf


def summarize_counts(counts):
    c = np.asarray(counts)
    return {"mean": float(c.mean()), "lo95": float(np.percentile(c, 2.5)), "hi95": float(np.percentile(c, 97.5)),
            "p_ge_13": float((c >= 13).mean()), "p_ge_15": float((c >= 15).mean()), "sd": float(c.std())}


def summarize_pmf(pmf):
    cdf = np.cumsum(pmf)
    mean = float((np.arange(len(pmf)) * pmf).sum())
    lo = int(np.searchsorted(cdf, 0.025))
    hi = int(np.searchsorted(cdf, 0.975))
    return {"mean": mean, "lo95": lo, "hi95": hi, "p_ge_13": float(pmf[13:].sum()) if len(pmf) > 13 else 0.0,
            "p_ge_15": float(pmf[15:].sum()) if len(pmf) > 15 else 0.0}


def main() -> int:
    from ._common import load_phase2
    cfg, an, cx, flips = load_phase2()
    pairs, cells, observed = factor_cells(cfg, flips)
    decisions = [(cfg.pair_name(p), s) for p in cfg.pairs for s in cfg.suites]
    assert len(decisions) == 30
    SEP = "qwen25->qwen3"
    res = {"_title": "POST HOC — not pre-registered", "S": S_SIM, "seed": SEED, "decisions": [list(d) for d in decisions]}

    # ---- observed (from the flip table, with the study's own helper and main-variant filter)
    def observed_count(factors, only=None):
        fl = [d for d in decisions if (only is None or d in only) and any(observed.get(d, {}).get(f, False) for f in factors)]
        return len(fl)
    h1 = list(cfg.groups["h1"])
    o_all = observed_count(h1)
    o_f11 = observed_count(h1 + ["F11"])
    assert o_all == 13 and o_f11 == 15, (o_all, o_f11)
    others = [d for d in decisions if d[0] != SEP]
    f16 = ["F1", "F2", "F3", "F4", "F5", "F6"]
    res["observed"] = {"F1-F6": {"all30": observed_count(f16), "excl_qwen25_qwen3_27": observed_count(f16, others)},
                       "F1-F10": {"all30": o_all, "excl_qwen25_qwen3_27": observed_count(h1, others)},
                       "F1-F10+F11": {"all30": o_f11, "excl_qwen25_qwen3_27": observed_count(h1 + ["F11"], others)},
                       "per_factor_flips_main_variant": {f: [sum(v.get(f, False) for v in observed.values()), sum(f in v for v in observed.values())]
                                                          for f in cfg.factors if any(f in v for v in observed.values())}}

    # ---- null, protocol D and protocol R
    for fam in ("D", "R"):
        pools = build_pools(an, cfg, fam)
        if fam == "D":                                        # check: the pools reproduce the pipeline's stress diffs
            rows = an.rows("D")
            worst = 0.0
            for pair, suite in decisions:
                old, new = pairs[pair]
                d = float((pools[(new, suite)].main_mean - pools[(old, suite)].main_mean).mean())
                worst = max(worst, abs(d - rows[(pair, suite)]["stress_diff"]))
            res["check_max_abs_diff_vs_pipeline_D"] = worst
            assert worst < 1e-9, worst
        out = {}
        p_i = pair_flip_prob(cfg, pools, pairs, decisions, S_SIM, SEED)
        out["rerun_flip_prob_mean"] = float(p_i.mean())
        out["p_i"] = {f"{p}/{s}": float(x) for (p, s), x in zip(decisions, p_i)}
        sets = {"F1-F6": ["F1", "F2", "F3", "F4", "F5", "F6"], "F1-F10": [f for f in NULL_FACTORS], "F1-F10+F11": [f for f in NULL_FACTORS] + ["F11"]}
        for name, fs in sets.items():
            cells_of = {d: [(f, fr) for f, fr in cells.get(d, []) if f in fs] for d in decisions}
            k_i = np.array([len(cells_of[d]) for d in decisions])
            flip = simulate(cfg, pools, pairs, decisions, cells_of, S_SIM, SEED + 1)
            idx27 = np.array([j for j, d in enumerate(decisions) if d[0] != SEP])
            pmf_ind = poisson_binomial(1 - (1 - p_i) ** k_i)
            pmf_ind27 = poisson_binomial((1 - (1 - p_i) ** k_i)[idx27])
            out[name] = {"k_i": {f"{p}/{s}": int(k) for (p, s), k in zip(decisions, k_i)}, "total_cells": int(k_i.sum()),
                         "exchangeable_all30": summarize_counts(flip.sum(axis=1)),
                         "exchangeable_excl_qwen25_qwen3_27": summarize_counts(flip[:, idx27].sum(axis=1)),
                         "independence_all30": summarize_pmf(pmf_ind),
                         "independence_excl_qwen25_qwen3_27": summarize_pmf(pmf_ind27),
                         "per_decision_prob_exchangeable": {f"{p}/{s}": float(x) for (p, s), x in zip(decisions, flip.mean(axis=0))}}
        for K in (10, 11):
            cells_of = {d: [(f"u{i}", set(pairs[d[0]])) for i in range(K)] for d in decisions}
            flip = simulate(cfg, pools, pairs, decisions, cells_of, S_SIM, SEED + 2)
            idx27 = np.array([j for j, d in enumerate(decisions) if d[0] != SEP])
            pmf_ind = poisson_binomial(1 - (1 - p_i) ** K)
            out[f"uniform_K{K}"] = {"exchangeable_all30": summarize_counts(flip.sum(axis=1)),
                                    "exchangeable_excl_qwen25_qwen3_27": summarize_counts(flip[:, idx27].sum(axis=1)),
                                    "independence_all30": summarize_pmf(pmf_ind),
                                    "independence_excl_qwen25_qwen3_27": summarize_pmf(poisson_binomial((1 - (1 - p_i) ** K)[idx27]))}
        res[fam] = out
        print("done", fam, flush=True)

    # ---- the study's own published S1.4 numbers (read from its output files), next to these
    import csv
    pub = {}
    with open(ADDENDUM_DIR / "s1_headline.csv", encoding="utf-8") as fh:
        pub["s1_headline_csv"] = list(csv.DictReader(fh))
    with open(ADDENDUM_DIR / "s1_per_decision.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    pub["s1_per_decision_n"] = len(rows)
    pub["s1_per_decision_expected_sum_check"] = sum(float(r["p_at_least_one_noise_flip"]) for r in rows)
    res["published_S1_4"] = pub
    (OUT / "POSTHOC_C_anyof11.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("wrote POSTHOC_C_anyof11.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
