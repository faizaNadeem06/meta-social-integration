"""WebSocket consumer for browser full-duplex voice agent sessions."""

from __future__ import annotations

import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from django.contrib.auth.models import AnonymousUser

from knowledge.services.voice_agent import handle_user_utterance

logger = logging.getLogger(__name__)


class VoiceAgentConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        user = self.scope.get("user")
        if user is None or isinstance(user, AnonymousUser) or not user.is_authenticated:
            await self.close(code=4401)
            return
        self.user = user
        self.history: list[dict] = []
        self.call_sid = None
        await self.accept()
        await self.send_json(
            {
                "type": "session.ready",
                "message": "Voice agent connected. Speak when ready.",
                "tools": [
                    "business_knowledge_search",
                    "end_call",
                    "transfer_call",
                ],
            }
        )

    async def disconnect(self, close_code):
        logger.info("Voice WS disconnected code=%s user=%s", close_code, getattr(self, "user", None))

    async def receive(self, text_data=None, bytes_data=None):
        if not text_data:
            return
        try:
            payload = json.loads(text_data)
        except json.JSONDecodeError:
            await self.send_json({"type": "error", "message": "Invalid JSON"})
            return

        msg_type = payload.get("type")
        if msg_type == "ping":
            await self.send_json({"type": "pong"})
            return

        if msg_type == "interrupt":
            # Client stopped TTS / barge-in — acknowledge
            await self.send_json({"type": "interrupted"})
            return

        if msg_type == "utterance":
            text = (payload.get("text") or "").strip()
            self.call_sid = payload.get("call_sid") or self.call_sid
            if not text:
                return
            await self.send_json({"type": "thinking", "text": text})
            result = await database_sync_to_async(handle_user_utterance)(
                text,
                user_id=self.user.id,
                call_sid=self.call_sid,
                history=list(self.history),
            )
            self.history.append({"role": "customer", "content": text})
            self.history.append({"role": "agent", "content": result.get("reply") or ""})
            await self.send_json(
                {
                    "type": "agent.reply",
                    "reply": result.get("reply"),
                    "tool_results": result.get("tool_results") or [],
                    "end_session": bool(result.get("end_session")),
                    "transfer": bool(result.get("transfer")),
                }
            )
            if result.get("end_session"):
                await self.send_json({"type": "session.end"})
                await self.close(code=1000)
            return

        await self.send_json({"type": "error", "message": f"Unknown type: {msg_type}"})

    async def send_json(self, data: dict):
        await self.send(text_data=json.dumps(data))
