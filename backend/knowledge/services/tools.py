"""Voice agent tools: knowledge search, end call, transfer call."""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

from knowledge.services.rag import answer

logger = logging.getLogger(__name__)

TOOL_DEFINITIONS = [
    {
        "name": "business_knowledge_search",
        "description": (
            "Search the business knowledge base (uploaded documents) and return "
            "an answer grounded in retrieved context."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Customer question to search for",
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "end_call",
        "description": (
            "Politely end the call when the customer says goodbye, "
            "wants to finish, or will talk later."
        ),
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "transfer_call",
        "description": (
            "Transfer the call to a human agent when the customer asks for a "
            "person, manager, or real human."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Short reason for transfer",
                }
            },
            "required": [],
        },
    },
]


def business_knowledge_search(*, query: str, user_id: int | None = None) -> dict[str, Any]:
    result = answer(query, user_id=user_id)
    return {
        "tool": "business_knowledge_search",
        "answer": result.get("answer", ""),
        "sources": result.get("sources") or [],
        "error": result.get("error"),
    }


def end_call(*, call_sid: str | None = None) -> dict[str, Any]:
    """End call via Twilio if configured; otherwise signal browser session to close."""
    twilio_result = None
    if call_sid and _twilio_ready():
        try:
            client = _twilio_client()
            client.calls(call_sid).update(status="completed")
            twilio_result = "hung_up"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Twilio hangup failed")
            twilio_result = f"error: {exc}"
    return {
        "tool": "end_call",
        "action": "end",
        "message": "Thank you for calling. Have a great day!",
        "twilio": twilio_result,
    }


def transfer_call(
    *, call_sid: str | None = None, reason: str = ""
) -> dict[str, Any]:
    number = getattr(settings, "HUMAN_TRANSFER_NUMBER", "") or ""
    twilio_result = None
    if call_sid and number and _twilio_ready():
        try:
            client = _twilio_client()
            # Redirect active call to human number
            twiml = f"<Response><Dial>{number}</Dial></Response>"
            client.calls(call_sid).update(twiml=twiml)
            twilio_result = "transferred"
        except Exception as exc:  # noqa: BLE001
            logger.exception("Twilio transfer failed")
            twilio_result = f"error: {exc}"
    return {
        "tool": "transfer_call",
        "action": "transfer",
        "human_number": number or None,
        "reason": reason,
        "message": (
            "I'll transfer you to a human agent now. Please hold."
            if number
            else "A human transfer number is not configured yet."
        ),
        "twilio": twilio_result,
    }


def run_tool(
    name: str,
    arguments: dict | None = None,
    *,
    user_id: int | None = None,
    call_sid: str | None = None,
) -> dict[str, Any]:
    args = arguments or {}
    if name == "business_knowledge_search":
        return business_knowledge_search(query=args.get("query") or "", user_id=user_id)
    if name == "end_call":
        return end_call(call_sid=call_sid)
    if name == "transfer_call":
        return transfer_call(call_sid=call_sid, reason=args.get("reason") or "")
    return {"tool": name, "error": f"Unknown tool: {name}"}


def _twilio_ready() -> bool:
    return bool(
        getattr(settings, "TWILIO_ACCOUNT_SID", "")
        and getattr(settings, "TWILIO_AUTH_TOKEN", "")
    )


def _twilio_client():
    from twilio.rest import Client

    return Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
