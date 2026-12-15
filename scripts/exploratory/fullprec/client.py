"""EXPLORATORY / POST HOC. A model client (the ModelClient protocol of upgradecanary/model/base.py) for fp16 Hugging Face weights.

Mirrors LlamaCppClient.generate (upgradecanary/model/llama_cpp_client.py:333-436) for the settings the study used under protocol D / F2:
native chat template rendered with one user turn (no tools), thinking switch via the template's enable_thinking, the same context-budget
check, max_tokens, sampling defaults top_p 0.95 / top_k 40 / min_p 0.05 / repeat_penalty 1.0, per-call temperature and seed.
The model itself sits behind a small backend object so the logic can be tested with a fake (see tests/test_fullprec.py)."""
from __future__ import annotations

from typing import Any, Protocol

from upgradecanary.model.llama_cpp_client import check_context_budget, native_render_kwargs


class Backend(Protocol):
    def render(self, user_prompt: str, enable_thinking: bool | None) -> str: ...
    def encode(self, text: str) -> list[int]: ...
    def generate_ids(self, ids: list[int], max_new_tokens: int, temperature: float, seed: int, top_k: int, top_p: float,
                     min_p: float, repeat_penalty: float) -> tuple[list[int], bool]:
        """-> (new token ids INCLUDING a final end-of-generation token if one was produced, hit_eos)."""
    def decode(self, ids: list[int]) -> str: ...
    def eos_ids(self) -> set[int]: ...
    def info(self) -> dict[str, Any]: ...


class FullPrecClient:
    def __init__(self, model_cfg: dict[str, Any], backend: Backend) -> None:
        if model_cfg.get("chat_wrapping", "native") != "native":
            raise ValueError("the full-precision check only implements chat_wrapping: native")
        self._b = backend
        self._n_ctx = int(model_cfg.get("n_ctx", 4096))
        self._temperature = float(model_cfg.get("temperature", 0.0))
        self._max_tokens = int(model_cfg.get("max_tokens", 256))
        self._seed = int(model_cfg.get("seed", 0))
        self._thinking = model_cfg.get("thinking", "default")
        if self._thinking not in ("default", "on", "off"):
            raise ValueError(f"model.thinking must be 'default', 'on', or 'off', got {self._thinking!r}")
        self._top_p = float(model_cfg.get("top_p", 0.95))
        self._top_k = int(model_cfg.get("top_k", 40))
        self._min_p = float(model_cfg.get("min_p", 0.05))
        self._repeat_penalty = float(model_cfg.get("repeat_penalty", 1.0))
        self._last_truncated: bool | None = None
        self._last_n_tokens: int | None = None
        self._cfg = {k: model_cfg.get(k) for k in ("hf_id", "dtype", "max_tokens", "thinking", "n_ctx")}

    def generate(self, prompt: str, context: dict[str, Any] | None = None, *, temperature: float | None = None, seed: int | None = None,
                 tools: list[dict[str, Any]] | None = None, response_schema: dict[str, Any] | None = None, top_p: float | None = None,
                 top_k: int | None = None, min_p: float | None = None, repeat_penalty: float | None = None) -> str:
        if tools or response_schema is not None:
            raise ValueError("full-precision check: protocol D / F2 only (prompt_format shared, no tools, no constrained decoding)")
        kw = native_render_kwargs(self._thinking, None)
        rendered = self._b.render(prompt, kw.get("enable_thinking"))
        ids = self._b.encode(rendered)
        check_context_budget(len(ids), self._max_tokens, self._n_ctx)
        new, hit_eos = self._b.generate_ids(
            ids, self._max_tokens, self._temperature if temperature is None else float(temperature),
            self._seed if seed is None else int(seed), self._top_k if top_k is None else int(top_k),
            self._top_p if top_p is None else float(top_p), self._min_p if min_p is None else float(min_p),
            self._repeat_penalty if repeat_penalty is None else float(repeat_penalty))
        eos = self._b.eos_ids()
        body = list(new)
        while body and body[-1] in eos:                      # the stop token is not part of the returned text (as in llama.cpp)
            body.pop()
        self._last_truncated = (not hit_eos) and len(new) >= self._max_tokens
        self._last_n_tokens = len(new)
        return self._b.decode(body)

    def last_truncated(self) -> bool | None:
        return self._last_truncated

    def last_n_tokens(self) -> int | None:
        return self._last_n_tokens

    def backend_info(self) -> dict[str, Any]:
        return {"provider": "fullprec_hf", **self._cfg, "thinking": self._thinking, "chat_wrapping": "native",
                "sampling_defaults_not_overridden": {"top_p": self._top_p, "top_k": self._top_k, "min_p": self._min_p,
                                                     "repeat_penalty": self._repeat_penalty}, **self._b.info()}
