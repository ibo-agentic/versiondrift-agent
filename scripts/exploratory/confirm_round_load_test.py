"""FEASIBILITY CHECK (planning only, not a result): load tests for the confirmation-round candidates.

    python -m scripts.exploratory.confirm_round_load_test --download --test [--models a b ...] [--delete-after]
    python -m scripts.exploratory.confirm_round_load_test --list

For each candidate GGUF (Q4_K_M):
  --download   fetch it from the named Hugging Face repo into models/<family>/ (resumable .part file), compute its SHA-256 and compare it
               with the SHA-256 Hugging Face publishes for that file (the LFS oid). A mismatch deletes the download.
  --test       load it with our llama.cpp client exactly as the study does (native chat template, n_ctx 4096, all layers on the GPU,
               max_tokens 1024 = the F1 budget, greedy, seed 1234) in a child process, send ONE made-up prompt that is not from any study
               suite (a fake get_time(city) tool, "What time is it in Paris?"), and record: peak GPU memory (nvidia-smi, sampled every
               0.2 s, absolute and above the pre-load baseline), whether it fits in the 8 GB card, the raw output, whether our parser finds a
               get_time call with city Paris, generated tokens, and tokens per second. Thinking models run twice: thinking on (template
               default) and off (model.thinking: off -> enable_thinking=false), with a check that the switch changes the output.
  --delete-after  remove the GGUF after its test (the record keeps repo, file and SHA-256, so it can be fetched again).

Results are merged into analysis/exploratory/FEASIBILITY_load_tests.json. Only one model runs at a time. Nothing here touches study tasks.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = REPO_ROOT / "analysis" / "exploratory" / "FEASIBILITY_load_tests.json"
GPU_TOTAL_MIB = 8188

# name: (models/ subfolder, HF repo, file, thinking by default?)
CANDIDATES = {
    "qwen2-1.5b": ("qwen", "Qwen/Qwen2-1.5B-Instruct-GGUF", "qwen2-1_5b-instruct-q4_k_m.gguf", False),
    "qwen2.5-1.5b": ("qwen", "Qwen/Qwen2.5-1.5B-Instruct-GGUF", "qwen2.5-1.5b-instruct-q4_k_m.gguf", False),
    "qwen2.5-3b": ("qwen", "Qwen/Qwen2.5-3B-Instruct-GGUF", "qwen2.5-3b-instruct-q4_k_m.gguf", False),
    "qwen3-1.7b": ("qwen", "unsloth/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf", True),
    "qwen3-4b": ("qwen", "Qwen/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf", True),
    "smollm2-1.7b": ("smollm", "bartowski/SmolLM2-1.7B-Instruct-GGUF", "SmolLM2-1.7B-Instruct-Q4_K_M.gguf", False),
    "smollm3-3b": ("smollm", "ggml-org/SmolLM3-3B-GGUF", "SmolLM3-Q4_K_M.gguf", True),
    "granite-3.1-2b": ("granite", "bartowski/granite-3.1-2b-instruct-GGUF", "granite-3.1-2b-instruct-Q4_K_M.gguf", False),
    "granite-3.2-2b": ("granite", "bartowski/ibm-granite_granite-3.2-2b-instruct-GGUF", "ibm-granite_granite-3.2-2b-instruct-Q4_K_M.gguf", False),
    "granite-3.3-2b": ("granite", "ibm-granite/granite-3.3-2b-instruct-GGUF", "granite-3.3-2b-instruct-Q4_K_M.gguf", False),
    "ministral-8b-2410": ("mistral", "bartowski/Ministral-8B-Instruct-2410-GGUF", "Ministral-8B-Instruct-2410-Q4_K_M.gguf", False),
    "ministral-3-8b-2512": ("mistral", "mistralai/Ministral-3-8B-Instruct-2512-GGUF", "Ministral-3-8B-Instruct-2512-Q4_K_M.gguf", False),
    "olmo-2-7b": ("olmo", "allenai/OLMo-2-1124-7B-Instruct-GGUF", "olmo-2-1124-7B-instruct-Q4_K_M.gguf", False),
    "olmo-3-7b": ("olmo", "bartowski/allenai_Olmo-3-7B-Instruct-GGUF", "allenai_Olmo-3-7B-Instruct-Q4_K_M.gguf", False),
    "falcon3-3b": ("falcon", "tiiuae/Falcon3-3B-Instruct-GGUF", "Falcon3-3B-Instruct-q4_k_m.gguf", False),
    "falcon-h1-3b": ("falcon", "tiiuae/Falcon-H1-3B-Instruct-GGUF", "Falcon-H1-3B-Instruct-Q4_K_M.gguf", False),
    # found by the second search (not in the original planning list): openbmb MiniCPM
    "minicpm4-8b": ("minicpm", "openbmb/MiniCPM4-8B-GGUF", "MiniCPM4-8B-Q4_K_M.gguf", False),
    "minicpm4.1-8b": ("minicpm", "openbmb/MiniCPM4.1-8B-GGUF", "MiniCPM4.1-8B-Q4_K_M.gguf", True),
}
DEFAULT_SET = [k for k in CANDIDATES if not k.startswith("minicpm")]

# ONE made-up prompt, in the study's shared JSON-in-prompt format; not from any suite
TOOL = {"tools": [{"name": "get_time", "description": "Get the current local time in a city.",
                   "args": {"city": {"type": "string", "required": True}}}]}
PROMPT = ("You are an agent that answers questions by calling tools.\nAvailable tool schema:\n" + json.dumps(TOOL, indent=2) +
          '\nReply with ONLY a single JSON object of the form {"name": <tool name>, "arguments": {<args>}}. '
          "No markdown fences, no explanation, no text before or after the JSON.\nQuestion: What time is it in Paris?\nAnswer:")


def local_path(name):
    sub, _, fname, _ = CANDIDATES[name]
    return REPO_ROOT / "models" / sub / fname


def api_json(url):
    r = subprocess.run(["curl", "-s", "-L", "-A", "generic-client", "--max-time", "60", url], capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout)


def published_sha(name):
    _, repo, fname, _ = CANDIDATES[name]
    tree = api_json(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true")
    f = next(x for x in tree if x.get("path") == fname)
    return (f.get("lfs") or {}).get("oid"), f.get("size")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def download(name):
    _, repo, fname, _ = CANDIDATES[name]
    dst = local_path(name)
    dst.parent.mkdir(parents=True, exist_ok=True)
    want_sha, want_size = published_sha(name)
    if not dst.exists():
        part = dst.with_suffix(dst.suffix + ".part")
        url = f"https://huggingface.co/{repo}/resolve/main/{fname}"
        r = subprocess.run(["curl", "-L", "-f", "-s", "-S", "-A", "generic-client", "-C", "-", "-o", str(part), url])
        if r.returncode != 0:
            raise SystemExit(f"{name}: download failed (curl exit {r.returncode})")
        part.rename(dst)
    got = sha256(dst)
    ok = (got == want_sha) and (dst.stat().st_size == want_size)
    if not ok:
        dst.unlink()
        raise SystemExit(f"{name}: SHA-256 or size mismatch; download removed")
    return {"repo": repo, "file": fname, "local_path": str(dst.relative_to(REPO_ROOT)).replace("\\", "/"), "bytes": want_size,
            "sha256": got, "sha256_matches_huggingface": ok}


def gpu_used_mib():
    r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True)
    return int(r.stdout.strip().splitlines()[0])


def run_child(name, thinking):
    """Run one load test in a fresh process while sampling GPU memory. Returns the child's JSON plus memory figures."""
    baseline = gpu_used_mib()
    peak = [baseline]
    stop = threading.Event()

    def sample():
        while not stop.is_set():
            try:
                peak[0] = max(peak[0], gpu_used_mib())
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.2)

    th = threading.Thread(target=sample, daemon=True)
    th.start()
    proc = subprocess.run([sys.executable, "-m", "scripts.exploratory.confirm_round_load_test", "--child", name, "--thinking", thinking],
                          cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8")
    stop.set()
    th.join()
    lines = [x for x in proc.stdout.splitlines() if x.startswith("RESULT ")]
    res = json.loads(lines[-1][7:]) if lines else {"error": (proc.stderr or "")[-800:]}
    res.update({"gpu_baseline_mib": baseline, "gpu_peak_mib": peak[0], "gpu_peak_above_baseline_mib": peak[0] - baseline,
                "fits_8gb": peak[0] < GPU_TOTAL_MIB and proc.returncode == 0, "child_exit_code": proc.returncode})
    return res


def child(name, thinking):
    sys.path.insert(0, str(REPO_ROOT / "analysis" / "audit"))
    import _dll_preload
    _dll_preload.preload()
    from upgradecanary.model.llama_cpp_client import LlamaCppClient
    from upgradecanary.parsing import extract_tool_call
    cfg = {"provider": "llama_cpp", "path": str(local_path(name)), "chat_wrapping": "native", "n_ctx": 4096, "n_gpu_layers": -1,
           "temperature": 0.0, "max_tokens": 1024, "seed": 1234, "thinking": thinking}
    t0 = time.perf_counter()
    client = LlamaCppClient(cfg)
    load_s = time.perf_counter() - t0
    t1 = time.perf_counter()
    out = client.generate(PROMPT, temperature=0.0, seed=1234)
    gen_s = time.perf_counter() - t1
    n_tok = len(client._llm.tokenize(out.encode("utf-8"), add_bos=False, special=True))
    call = extract_tool_call(out)
    call_strict = extract_tool_call(out, thinking_policy="strict")
    good = lambda c: bool(c) and c.get("name") == "get_time" and str((c.get("arguments") or {}).get("city", "")).strip().lower() == "paris"
    think_text = out.split("<think>", 1)[1].split("</think>", 1)[0].strip() if "<think>" in out else ""
    res = {"model": name, "thinking_setting": thinking, "load_seconds": round(load_s, 1), "generation_seconds": round(gen_s, 2),
           "generated_tokens": n_tok, "tokens_per_second": round(n_tok / gen_s, 1) if gen_s > 0 else None,
           "hit_1024_limit": client.last_truncated(), "parseable_call_main_rule": bool(call), "correct_call_main_rule": good(call),
           "correct_call_strict_thinking_rule": good(call_strict), "output_has_think_block": "<think>" in out,
           "think_block_nonempty": bool(think_text), "raw_output": out,
           "native_chat_template_found": client.backend_info().get("native_chat_template_found")}
    print("RESULT " + json.dumps(res), flush=True)


def load_results():
    return json.loads(OUT_JSON.read_text(encoding="utf-8")) if OUT_JSON.exists() else {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", nargs="*", default=None)
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--delete-after", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--child")
    ap.add_argument("--thinking", default="default")
    a = ap.parse_args(argv)
    if a.child:
        child(a.child, a.thinking)
        return 0
    names = a.models or DEFAULT_SET
    if a.list:
        for n in names:
            print(n, *CANDIDATES[n][1:3])
        return 0
    results = load_results()
    for n in names:
        rec = results.get(n, {"label": "FEASIBILITY CHECK, not a result"})
        if a.download:
            rec["download"] = download(n)
            print(n, "downloaded, sha256 ok", flush=True)
        if a.test:
            modes = ["default", "off"] if CANDIDATES[n][3] else ["default"]
            rec["tests"] = {m: run_child(n, m) for m in modes}
            if CANDIDATES[n][3]:
                on, off = rec["tests"]["default"], rec["tests"]["off"]
                rec["thinking_switch_works"] = bool(on.get("think_block_nonempty")) and not off.get("think_block_nonempty") and \
                    on.get("raw_output") != off.get("raw_output")
            print(n, {m: (t.get("fits_8gb"), t.get("gpu_peak_mib"), t.get("correct_call_main_rule"), t.get("tokens_per_second"))
                      for m, t in rec["tests"].items()}, flush=True)
        if a.delete_after and local_path(n).exists():
            local_path(n).unlink()
            rec["deleted_after_test"] = True
        results[n] = rec
        OUT_JSON.write_text(json.dumps(results, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
