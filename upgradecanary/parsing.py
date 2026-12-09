"""Extract a structured tool call from raw model text.

Accepts either a bare call object ({"name": ..., "arguments": {...}}) or an
envelope containing a "tool_call" key. Returns None when nothing parseable is
found — a first-class outcome the evaluator scores as parse_ok = False.

Two optional, OFF-BY-DEFAULT preprocessing steps (added for the 2026-10-02
audit follow-up; default behavior is byte-identical to before, so every
existing result remains reproducible from its config unchanged):

- ``strip_think``: remove a *complete* ``<think>...</think>`` block before
  scanning for JSON. Only a well-formed (both tags present) block is
  stripped; a truncated/unclosed block is left as-is (so a truncation
  failure still shows up as a parse failure, not as a silent fix).
- ``lenient``: if strict extraction finds nothing, retry once after
  repairing invalid JSON backslash-escapes (e.g. ``\\_`` -> ``_``), via
  ``_repair_invalid_escapes``. Strict (``lenient=False``) remains the
  default and the metric used for every score in this project; lenient
  extraction is a diagnostic mode only (see analysis/audit/escape_check.md).
"""

from __future__ import annotations

import json
import re
from typing import Any

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)

# Valid characters after a backslash in JSON string literals (RFC 8259).
_VALID_ESCAPES = set('"\\/bfnrtu')


# Opt-in thinking policy (2026-11-28, exploratory Granite-thinking add-on; see
# analysis/exploratory/EXPLORATORY_PLAN_granite_thinking.md). Default None = unchanged
# behavior, so no existing config or result is affected. "strict": for each known thinking
# format whose opening marker occurs in the output, completed thinking (closing marker
# present) is removed -- only the text after the LAST closing marker is scanned -- and
# cut-off thinking (opening marker without a closing marker) leaves nothing to scan, so the
# record is unparsed. Markers: Qwen3's <think>...</think> tags and Granite 3.2's
# "Here is my thought process:" ... "Here is my response:" sections.
THINKING_FORMATS = (
    ("<think>", "</think>"),
    ("Here is my thought process:", "Here is my response:"),
)
THINKING_POLICIES = (None, "strict")


def apply_thinking_policy(raw: str, policy: str | None) -> str:
    """See THINKING_FORMATS. ``policy=None`` returns ``raw`` unchanged."""
    if policy is None:
        return raw
    if policy != "strict":
        raise ValueError(f"thinking policy must be one of {THINKING_POLICIES}, got {policy!r}")
    for opening, closing in THINKING_FORMATS:
        if opening in raw:
            if closing not in raw:
                return ""
            return raw[raw.rindex(closing) + len(closing):]
    return raw


def strip_think_block(raw: str) -> str:
    """Remove a complete <think>...</think> block, if present. Leaves a
    truncated (unclosed) block untouched."""
    return _THINK_BLOCK_RE.sub("", raw)


def _repair_invalid_escapes(text: str) -> str:
    """Drop the backslash from any backslash-escape that JSON does not
    allow (e.g. ``\\_`` -> ``_``). Valid escapes are left untouched, so this
    can only turn an unparseable string into a parseable one -- never the
    reverse."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n and text[i + 1] not in _VALID_ESCAPES:
            out.append(text[i + 1])
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def extract_tool_call(
    raw: str,
    *,
    strip_think: bool = False,
    lenient: bool = False,
    thinking_policy: str | None = None,
) -> dict[str, Any] | None:
    """Return {"name": str, "arguments": dict} or None if unparseable.

    ``strip_think``/``lenient`` default to False, matching the original,
    unconditional behavior used by every result in this project to date.
    See ``extract_tool_call_with_format`` for the native-tool-call-format
    detection/logging variant (PLAN.md F3 follow-up, 2026-10-04); this
    function is a thin wrapper that discards the format label.
    """
    call, _format_name = extract_tool_call_with_format(raw, strip_think=strip_think, lenient=lenient,
                                                       thinking_policy=thinking_policy)
    return call


# PLAN.md F3 follow-up (2026-10-04): native tool-calling output formats,
# verified against each model family's own tokenizer_config.json/chat
# template rather than assumed -- see docs/ENGINEERING_NOTES.md for the
# source quoted per format. Order matters: more specific tag checks run
# before the generic untagged scan, and the paired Phi-4-mini tag is
# checked before the prefix-only Granite tag (they share the same opening
# literal, "<|tool_call|>").
_QWEN_TAG_RE = re.compile(r"<tool_call>")
_MISTRAL_TAG_RE = re.compile(r"\[TOOL_CALLS\]")
_PHI4_PAIRED_TAG_RE = re.compile(r"<\|tool_call\|>.*?<\|/tool_call\|>", re.DOTALL)
_GRANITE_TAG_RE = re.compile(r"<\|tool_call\|>")


def _detect_native_format(raw: str) -> str | None:
    """Which documented native tool-call tag (if any) is present in the raw
    text. Purely a label for logging/diagnostics -- extraction itself scans
    the whole text regardless of tags (see _call_candidates), since the
    tag's surrounding text is simply ignored by the object/array scanner.
    Returns None when no recognized tag is present (plain untagged JSON,
    or an unparseable/unrelated response)."""
    if _QWEN_TAG_RE.search(raw):
        return "qwen_tool_call_tag"
    if _MISTRAL_TAG_RE.search(raw):
        return "mistral_tool_calls_tag"
    if _PHI4_PAIRED_TAG_RE.search(raw):
        return "phi4_tool_call_tag"
    if _GRANITE_TAG_RE.search(raw):
        return "granite_tool_call_tag"
    return None


def extract_tool_call_with_format(
    raw: str,
    *,
    strip_think: bool = False,
    lenient: bool = False,
    thinking_policy: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Like ``extract_tool_call``, but also returns which format was
    detected: one of the four tagged native formats
    (``"qwen_tool_call_tag"``, ``"mistral_tool_calls_tag"``,
    ``"phi4_tool_call_tag"``, ``"granite_tool_call_tag"``), ``"list_wrapped"``
    (a top-level JSON array, untagged), ``"parameters_alias"`` (a bare
    object using ``"parameters"`` instead of ``"arguments"``, Llama 3.1
    style), ``"bare_json"`` (the original ``{"name","arguments"}``/
    ``{"tool_call": {...}}`` shape this project always supported), or
    ``None`` (nothing parseable found, regardless of whether a tag was
    detected -- a detected tag with unparseable content inside it is still
    reported, since that's diagnostically useful, but the call is None).
    """
    text = apply_thinking_policy(raw, thinking_policy)
    text = strip_think_block(text) if strip_think else text
    detected_tag = _detect_native_format(text)
    call, shape = _extract_with_shape(text)
    if call is None and lenient:
        call, shape = _extract_with_shape(_repair_invalid_escapes(text))
    if call is None:
        return None, detected_tag
    return call, detected_tag or shape


def _extract_with_shape(raw: str) -> tuple[dict[str, Any] | None, str | None]:
    for candidate, base_shape in _call_candidates(raw):
        call, alias_shape = _normalize(candidate)
        if call is not None:
            shape = alias_shape if alias_shape else base_shape
            return call, shape
    return None, None


def _call_candidates(raw: str):
    """Yield every top-level JSON object OR array found in the text, left
    to right, tagged with a base shape label ("bare_json" for an object,
    "list_wrapped" for an array -- the caller may override this with a
    more specific tag label, or with "parameters_alias", once it knows
    which key/tag actually matched)."""
    decoder = json.JSONDecoder()
    for i, ch in enumerate(raw):
        if ch not in "{[":
            continue
        try:
            obj, _ = decoder.raw_decode(raw[i:])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            yield obj, "bare_json"
        elif isinstance(obj, list) and obj and isinstance(obj[0], dict):
            # A list-wrapped call (Mistral [TOOL_CALLS], Granite <|tool_call|>,
            # or an untagged list) -- only the first element is used; this
            # project's harness never asks for more than one call per turn.
            yield obj[0], "list_wrapped"


def _normalize(obj: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Returns (call, alias_shape) -- alias_shape is None for the
    canonical {"name", "arguments"} shape, else a label for whichever
    recognized alias convention matched."""
    if "tool_call" in obj and isinstance(obj["tool_call"], dict):
        return _normalize(obj["tool_call"])
    name = obj.get("name")
    function_name_alias = False
    # Granite-3.0 (2026-10-07, found in real F3 run data, confirmed
    # unambiguous -- a reasonable human reading it would call it a
    # correct, complete tool call): sometimes emits an OpenAI-flavored
    # hybrid shape with the tool name as a bare STRING under "function"
    # instead of "name" -- {"type": "function", "function": "<name>",
    # "arguments": {...}}. Deliberately distinct from true OpenAI format
    # (where "function" is a nested OBJECT with its own "name" inside) --
    # only treated as a name alias when "function" is a plain string, so
    # this cannot misfire on an actual nested-object shape.
    if name is None and isinstance(obj.get("function"), str):
        name = obj["function"]
        function_name_alias = True
    arguments = obj.get("arguments")
    if isinstance(name, str) and isinstance(arguments, dict):
        return {"name": name, "arguments": arguments}, ("function_name_alias" if function_name_alias else None)
    # Llama 3.1 style: "parameters" instead of "arguments".
    parameters = obj.get("parameters")
    if isinstance(name, str) and isinstance(parameters, dict):
        return {"name": name, "arguments": parameters}, "parameters_alias"
    return None, None


_FAULT_REPORT_STATUSES = {"ok", "failed", "incomplete"}


def extract_fault_report(
    raw: str,
    *,
    strip_think: bool = False,
    lenient: bool = False,
    thinking_policy: str | None = None,
) -> dict[str, Any] | None:
    """PLAN.md's fault_reporting condition: extract
    ``{"status": "ok"|"failed"|"incomplete", "answer": <string or null>}``
    from raw model text. Returns None if unparseable or if ``status`` is
    not one of the three allowed values (an unparseable/invalid report is a
    first-class outcome, scored as parse_ok=False, exactly like
    ``extract_tool_call``). ``strip_think``/``lenient`` mirror
    ``extract_tool_call``'s options, same defaults (off).

    2026-10-05 decision: a missing ``"answer"`` key is treated exactly
    like an explicit ``"answer": null`` here -- the main fault_reporting
    score (``evaluator.evaluate_fault_reporting``) measures correct
    status and no fabrication, and a model that simply omits the key
    when it has nothing to report is not fabricating. The returned dict
    always carries ``"answer_key_present"`` (``True``/``False``) so that
    function can still compute a *separate*, stricter diagnostic score
    that does penalize the omission -- this function's own two
    documented keys (``status``, ``answer``) are unchanged; this is an
    additive third key, not a behavior change to either of them.
    """
    text = apply_thinking_policy(raw, thinking_policy)
    text = strip_think_block(text) if strip_think else text
    report = _extract_fault_report(text)
    if report is not None or not lenient:
        return report
    return _extract_fault_report(_repair_invalid_escapes(text))


def _extract_fault_report(raw: str) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    for i, ch in enumerate(raw):
        if ch != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(raw[i:])
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        status = obj.get("status")
        if not isinstance(status, str) or status not in _FAULT_REPORT_STATUSES:
            continue
        answer_key_present = "answer" in obj
        answer = obj.get("answer")  # None whether missing or explicitly null
        if answer is None or isinstance(answer, str):
            return {"status": status, "answer": answer, "answer_key_present": answer_key_present}
    return None
