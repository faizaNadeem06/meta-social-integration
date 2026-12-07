"""Local voice-agent turn handler with tool calling via Ollama."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from knowledge.services.prompts import VOICE_SYSTEM_PROMPT
from knowledge.services.rag import chat_ollama
from knowledge.services.tools import TOOL_DEFINITIONS, run_tool

logger = logging.getLogger(__name__)

TOOL_HINT = """
You have these tools. When you need one, reply with ONLY a JSON object on a single line:
{"tool":"business_knowledge_search","arguments":{"query":"..."}}
{"tool":"end_call","arguments":{}}
{"tool":"transfer_call","arguments":{"reason":"..."}}

Otherwise reply with normal spoken text only (no JSON).
Tools available:
""" + json.dumps(TOOL_DEFINITIONS)


def handle_user_utterance(
    text: str,
    *,
    user_id: int | None = None,
    call_sid: str | None = None,
    history: list[dict] | None = None,
) -> dict[str, Any]:
    """
    Process one user utterance. May invoke tools (including nested knowledge search).
    Returns { reply, tool_results, end_session, transfer }.
    """
    utterance = (text or "").strip()
    if not utterance:
        return {
            "reply": "I didn't catch that. Could you repeat?",
            "tool_results": [],
            "end_session": False,
            "transfer": False,
        }

    # Fast-path intent heuristics so tools still work if the model ignores JSON format
    lower = utterance.lower()
    if _wants_end(lower):
        result = run_tool("end_call", {}, user_id=user_id, call_sid=call_sid)
        return {
            "reply": result["message"],
            "tool_results": [result],
            "end_session": True,
            "transfer": False,
        }
    if _wants_human(lower):
        result = run_tool(
            "transfer_call",
            {"reason": "customer requested human"},
            user_id=user_id,
            call_sid=call_sid,
        )
        return {
            "reply": result["message"],
            "tool_results": [result],
            "end_session": True,
            "transfer": True,
        }

    system = VOICE_SYSTEM_PROMPT + "\n" + TOOL_HINT
    user_prompt = utterance
    if history:
        recent = history[-6:]
        lines = [f"{m['role']}: {m['content']}" for m in recent]
        user_prompt = "Recent conversation:\n" + "\n".join(lines) + f"\n\nCustomer: {utterance}"

    try:
        raw = chat_ollama(system, user_prompt)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Voice agent LLM failed")
        # Fall back to direct knowledge search
        result = run_tool(
            "business_knowledge_search",
            {"query": utterance},
            user_id=user_id,
            call_sid=call_sid,
        )
        return {
            "reply": result.get("answer")
            or "Sorry, I'm having trouble right now. Please try again.",
            "tool_results": [result],
            "end_session": False,
            "transfer": False,
            "error": str(exc),
        }

    tool_call = _parse_tool_json(raw)
    if tool_call:
        name = tool_call.get("tool") or ""
        args = tool_call.get("arguments") or {}
        result = run_tool(name, args, user_id=user_id, call_sid=call_sid)
        if name == "business_knowledge_search":
            return {
                "reply": result.get("answer") or "I couldn't find that in our documents.",
                "tool_results": [result],
                "end_session": False,
                "transfer": False,
            }
        if name == "end_call":
            return {
                "reply": result.get("message") or "Goodbye!",
                "tool_results": [result],
                "end_session": True,
                "transfer": False,
            }
        if name == "transfer_call":
            return {
                "reply": result.get("message") or "Transferring you now.",
                "tool_results": [result],
                "end_session": True,
                "transfer": True,
            }

    # Model answered without tools — still ground with knowledge if it looks like a question
    if "?" in utterance or _looks_like_business_question(lower):
        result = run_tool(
            "business_knowledge_search",
            {"query": utterance},
            user_id=user_id,
            call_sid=call_sid,
        )
        # Prefer grounded answer if retrieval worked
        if result.get("answer") and not result.get("error"):
            return {
                "reply": result["answer"],
                "tool_results": [result],
                "end_session": False,
                "transfer": False,
            }

    return {
        "reply": raw.strip(),
        "tool_results": [],
        "end_session": False,
        "transfer": False,
    }


def _parse_tool_json(text: str) -> dict | None:
    text = (text or "").strip()
    if not text:
        return None
    # Try whole string
    try:
        data = json.loads(text)
        if isinstance(data, dict) and "tool" in data:
            return data
    except json.JSONDecodeError:
        pass
    # Find embedded JSON object
    match = re.search(r"\{[^{}]*\"tool\"[^{}]*\}", text)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict) and "tool" in data:
                return data
        except json.JSONDecodeError:
            return None
    return None


def _wants_end(lower: str) -> bool:
    phrases = (
        "goodbye",
        "good bye",
        "bye",
        "talk later",
        "call later",
        "end the call",
        "hang up",
        "that's all",
        "thats all",
        "no more questions",
    )
    return any(p in lower for p in phrases)


def _wants_human(lower: str) -> bool:
    phrases = (
        "speak to a human",
        "talk to a human",
        "real person",
        "real human",
        "speak to someone",
        "talk to someone",
        "manager",
        "transfer me",
        "customer service agent",
        "live agent",
    )
    return any(p in lower for p in phrases)


def _looks_like_business_question(lower: str) -> bool:
    starters = (
        "what",
        "when",
        "where",
        "how",
        "who",
        "which",
        "do you",
        "can you",
        "is there",
        "are you",
        "tell me",
        "price",
        "hours",
        "open",
        "policy",
        "refund",
        "shipping",
    )
    return any(lower.startswith(s) or f" {s}" in lower for s in starters)
