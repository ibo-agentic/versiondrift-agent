"""Shard plan for the MiniCPM pair on Kaggle (DEVIATIONS.md, 2026-12-14): the 210 Kaggle units split over N parallel shards.

    python -m scripts.confirm.shards [--shards 8]        # prints the expected hours per shard; changes nothing

Rules
- The units are exactly those of `plan_confirm.units("kaggle")`, taken unchanged (same ids, seeds, temperatures, prompts, settings).
  This module only decides which shard and which GPU runs which unit; it never builds, edits or re-orders a unit's content.
- Every unit is in exactly one lane. A lane is (shard k, GPU g): N shards x 2 T4 GPUs = 2N lanes. Within a lane the units keep plan order.
- The split is a pure function of the plan and of the fixed planning weights below, so every account computes the same split.
  The weights are planning numbers only (minutes per unit on the laptop, per model and condition) used to balance the lanes.
  They are never compared with a result and are not read from any results folder.
  Source of the weights: laptop minutes per unit measured on finished laptop units (timing field only): olmo-2/olmo-3 about 3.8
  (x1.1 for the larger MiniCPM4-8B = 4.2); thinking model: qwen3-4b D 17.6, F1 25.4, F2 2.7, D_RERUN 27.0, each x1.84
  (qwen3-4b / MiniCPM4.1 tokens per second in the load tests, FEASIBILITY_load_tests.json). The thinking part is a guess (+-25%).
- Balancing: longest-weight-first onto the least-loaded lane (ties: lowest lane number), so lane loads differ by less than one unit."""
from __future__ import annotations

import argparse

from .plan_confirm import units

DEFAULT_SHARDS = 8       # DEVIATIONS.md 2026-12-14 (second entry): 4 accounts x 2 concurrent sessions; first plan was 5
GPUS_PER_SHARD = 2
SESSION_BUDGET_H = 11.0  # a Kaggle session starts no new unit after this (kaggle/confirm notebook)
T4_FACTOR = 1.6          # Kaggle T4 minutes = laptop minutes x 1.6 per GPU (measured in Phase 2, PLANNING_confirm_round.md)

WEIGHT_MIN = {
    ("minicpm4-8b", "D"): 4.2, ("minicpm4-8b", "F1"): 4.2, ("minicpm4-8b", "D_RERUN"): 4.2,
    ("minicpm4.1-8b", "D"): 32.4, ("minicpm4.1-8b", "F1"): 46.7, ("minicpm4.1-8b", "F2"): 5.0, ("minicpm4.1-8b", "D_RERUN"): 49.7,
}


def weight(u: dict) -> float:
    try:
        return WEIGHT_MIN[(u["model"], u["condition"])]
    except KeyError:
        raise KeyError(f"no planning weight for {u['model']} / {u['condition']}") from None


def _check(n_shards: int) -> None:
    if not isinstance(n_shards, int) or n_shards < 1:
        raise ValueError(f"the number of shards must be a whole number of at least 1, not {n_shards!r}")


def lanes(n_shards: int = DEFAULT_SHARDS) -> list[list[dict]]:
    """All 2N lanes. Lane index = (shard - 1) * 2 + gpu. Each lane lists its units in plan order."""
    _check(n_shards)
    allu = units("kaggle")
    pos = {u["id"]: i for i, u in enumerate(allu)}
    n = n_shards * GPUS_PER_SHARD
    load, out = [0.0] * n, [[] for _ in range(n)]
    for u in sorted(allu, key=lambda x: (-weight(x), x["id"])):
        i = min(range(n), key=lambda j: (load[j], j))
        out[i].append(u)
        load[i] += weight(u)
    for lane in out:
        lane.sort(key=lambda x: pos[x["id"]])
    return out


def lane_units(n_shards: int, shard: int, gpu: int) -> list[dict]:
    _check(n_shards)
    if not isinstance(shard, int) or not 1 <= shard <= n_shards:
        raise ValueError(f"shard must be 1..{n_shards}, not {shard!r}")
    if gpu not in (0, 1):
        raise ValueError(f"gpu must be 0 or 1, not {gpu!r}")
    return lanes(n_shards)[(shard - 1) * GPUS_PER_SHARD + gpu]


def shard_units(n_shards: int, shard: int) -> list[dict]:
    """Both lanes of a shard, in plan order."""
    both = lane_units(n_shards, shard, 0) + lane_units(n_shards, shard, 1)
    pos = {u["id"]: i for i, u in enumerate(units("kaggle"))}
    return sorted(both, key=lambda x: pos[x["id"]])


def report(n_shards: int = DEFAULT_SHARDS) -> list[dict]:
    """Expected hours per lane and per shard (planning estimate; T4 hours = laptop hours x 1.6)."""
    ls = lanes(n_shards)
    rows = []
    for k in range(1, n_shards + 1):
        lane_h = [sum(weight(u) for u in ls[(k - 1) * 2 + g]) / 60 * T4_FACTOR for g in (0, 1)]
        rows.append({"shard": k, "units": [len(ls[(k - 1) * 2]), len(ls[(k - 1) * 2 + 1])], "thinking_units": sum(
            1 for g in (0, 1) for u in ls[(k - 1) * 2 + g] if u["model"] == "minicpm4.1-8b"),
            "t4_hours_per_gpu": lane_h, "wall_hours": max(lane_h), "gpu_hours": sum(lane_h)})
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--shards", type=int, default=DEFAULT_SHARDS)
    a = ap.parse_args(argv)
    rows = report(a.shards)
    print(f"{a.shards} shards x 2 T4 GPUs; planning estimate, +-25% on the thinking units (not measured on a T4)\n")
    print("shard  units (GPU0+GPU1)  of which minicpm4.1  hours GPU0  hours GPU1  wall hours")
    for r in rows:
        print(f"{r['shard']:>5}  {r['units'][0]:>3}+{r['units'][1]:<3} = {sum(r['units']):>3}      {r['thinking_units']:>3}"
              f"              {r['t4_hours_per_gpu'][0]:>6.1f}      {r['t4_hours_per_gpu'][1]:>6.1f}     {r['wall_hours']:>6.1f}")
    tot = sum(r["gpu_hours"] for r in rows)
    slow = max(r["wall_hours"] for r in rows)
    print(f"\nall shards: {tot:.0f} T4 GPU-hours; the slowest shard needs about {slow:.1f} h of wall clock "
          f"({slow * 0.75:.1f} to {slow * 1.25:.1f} h with +-25%). A session starts no new unit after {SESSION_BUDGET_H:.0f} h: "
          + ("every shard fits in one session even at +25%." if slow * 1.25 <= SESSION_BUDGET_H
             else "some shards may need a second, short session."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
