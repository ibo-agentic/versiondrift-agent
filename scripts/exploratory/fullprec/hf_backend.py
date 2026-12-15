"""EXPLORATORY / POST HOC. Hugging Face transformers backend (fp16, one sequence at a time, no padding). torch and transformers are
imported only here, when a backend is built."""
from __future__ import annotations

from typing import Any

from .sampling import llama_chain_logits


class TransformersBackend:
    def __init__(self, hf_id: str, dtype: str = "float16", device: str | None = None) -> None:
        import torch
        import transformers
        from transformers import AutoModelForCausalLM, AutoTokenizer
        if dtype != "float16":
            raise ValueError("the plan fixes fp16")
        self._torch, self._tf = torch, transformers
        self.hf_id = hf_id
        self._device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(hf_id)
        try:                                                      # transformers >= 4.56 calls it dtype, older versions torch_dtype
            model = AutoModelForCausalLM.from_pretrained(hf_id, dtype=torch.float16, attn_implementation="sdpa")
        except TypeError:
            model = AutoModelForCausalLM.from_pretrained(hf_id, torch_dtype=torch.float16, attn_implementation="sdpa")
        self.model = model.to(self._device).eval()
        if self.model.dtype != torch.float16:
            raise RuntimeError(f"weights loaded as {self.model.dtype}, not float16")
        gc = self.model.generation_config.eos_token_id
        self._eos = set(gc if isinstance(gc, (list, tuple)) else [gc])
        self._pad = min(self._eos)

    def render(self, user_prompt: str, enable_thinking: bool | None) -> str:
        kw = {} if enable_thinking is None else {"enable_thinking": enable_thinking}
        return self.tok.apply_chat_template([{"role": "user", "content": user_prompt}], tokenize=False, add_generation_prompt=True, **kw)

    def encode(self, text: str) -> list[int]:
        return self.tok(text, add_special_tokens=False)["input_ids"]

    def decode(self, ids: list[int]) -> str:
        return self.tok.decode(ids, skip_special_tokens=True)

    def eos_ids(self) -> set[int]:
        return set(self._eos)

    def info(self) -> dict[str, Any]:
        return {"engine": "transformers", "transformers_version": self._tf.__version__, "torch_version": self._torch.__version__,
                "device": self._device, "weights_dtype": "float16", "eos_token_ids": sorted(self._eos), "attn_implementation": "sdpa",
                "gpu": self._torch.cuda.get_device_name(0) if self._device == "cuda" else None}

    def _processor(self, temperature, top_k, top_p, min_p):
        torch = self._torch

        class LlamaOrder(self._tf.LogitsProcessor):
            def __call__(self, input_ids, scores):
                x = scores[0].float().cpu().numpy()
                if temperature > 0:
                    y = llama_chain_logits(x, top_k, top_p, min_p, temperature)
                else:
                    if not (x == x).all() or not abs(x).max() < float("inf"):
                        raise FloatingPointError("non-finite logits")
                    y = x
                return torch.from_numpy(y).to(scores.device, scores.dtype if temperature <= 0 else torch.float32).unsqueeze(0)

        return LlamaOrder()

    def generate_ids(self, ids, max_new_tokens, temperature, seed, top_k, top_p, min_p, repeat_penalty):
        torch = self._torch
        if repeat_penalty != 1.0:
            raise ValueError("repeat_penalty must be 1.0 (the study's value)")
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
        gc = self._tf.GenerationConfig(max_new_tokens=max_new_tokens, do_sample=temperature > 0, temperature=1.0, top_k=0, top_p=1.0,
                                       repetition_penalty=1.0, num_beams=1, eos_token_id=sorted(self._eos), pad_token_id=self._pad)
        x = torch.tensor([ids], device=self._device)
        with torch.no_grad():
            out = self.model.generate(input_ids=x, attention_mask=torch.ones_like(x), generation_config=gc,
                                      logits_processor=self._tf.LogitsProcessorList([self._processor(temperature, top_k, top_p, min_p)]))
        new = out[0, len(ids):].tolist()
        return new, bool(new) and new[-1] in self._eos
