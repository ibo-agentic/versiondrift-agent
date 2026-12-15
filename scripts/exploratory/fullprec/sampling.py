"""EXPLORATORY / POST HOC. The sampler chain of llama.cpp (as built by llama-cpp-python 0.3.35 `_init_sampler`, llama.py:704-790) in numpy:
top_k -> top_p (min_keep 1) -> min_p (min_keep 1) -> temperature -> sample. Hugging Face applies temperature FIRST and has its own
order, so the full-precision runs use this chain to keep the sampling rule the same as in the main study.
No torch import here (testable without it)."""
from __future__ import annotations

import numpy as np


def llama_chain_logits(logits, top_k: int, top_p: float, min_p: float, temperature: float) -> np.ndarray:
    """Filtered, temperature-scaled logits (removed tokens = -inf); softmax of the result is the sampling distribution."""
    x = np.asarray(logits, dtype=np.float64)
    if not np.all(np.isfinite(x)):
        raise FloatingPointError("non-finite logits")
    n = x.shape[0]
    keep = np.arange(n)
    if 0 < top_k < n:                                           # top_k: the k largest
        keep = np.argpartition(-x, top_k - 1)[:top_k]
    order = keep[np.argsort(-x[keep], kind="stable")]           # candidates sorted by logit, descending
    z = x[order] - x[order][0]
    p = np.exp(z)
    p /= p.sum()
    if top_p < 1.0:                                             # top_p: smallest prefix whose mass reaches top_p (crossing token kept)
        cum = np.cumsum(p)
        last = int(np.searchsorted(cum, top_p, side="left")) + 1
        order, p = order[:max(1, last)], p[:max(1, last)]
    if min_p > 0.0:                                             # min_p: keep p >= min_p * p_max (of the remaining candidates)
        ok = p >= min_p * p[0]
        ok[0] = True
        order = order[ok]
    out = np.full(n, -np.inf)
    out[order] = x[order] / temperature
    return out


def sample(logits, top_k: int, top_p: float, min_p: float, temperature: float, rng: np.random.Generator) -> int:
    f = llama_chain_logits(logits, top_k, top_p, min_p, temperature)
    p = np.exp(f - f.max())
    p /= p.sum()
    return int(rng.choice(len(p), p=p))
