"""RAG auto-reply for inbound Messenger / WhatsApp messages."""

from __future__ import annotations

import logging

from django.utils import timezone

from knowledge.services.rag import answer
from messaging.models import Conversation, Message
from social.models import FacebookPage, WhatsAppPhoneNumber
from social.services.meta import MetaAPIError, MetaClient

logger = logging.getLogger(__name__)


def maybe_auto_reply(
    *,
    conversation: Conversation,
    inbound_text: str,
    direction: str,
) -> None:
    if direction != Message.DIRECTION_IN:
        return
    text = (inbound_text or "").strip()
    if not text:
        return

    owner_id = _owner_user_id(conversation)
    try:
        result = answer(text, user_id=owner_id)
        reply = (result.get("answer") or "").strip()
    except Exception:  # noqa: BLE001
        logger.exception("RAG auto-reply generation failed")
        return

    if not reply:
        return

    client = MetaClient()
    mid = ""
    raw: dict = {}

    try:
        if conversation.channel == Conversation.CHANNEL_MESSENGER and conversation.page:
            page: FacebookPage = conversation.page
            raw = client.send_messenger_text(
                page.page_access_token,
                conversation.external_user_id,
                reply,
            )
            mid = raw.get("message_id") or ""
        elif (
            conversation.channel == Conversation.CHANNEL_WHATSAPP
            and conversation.whatsapp_phone
        ):
            phone: WhatsAppPhoneNumber = conversation.whatsapp_phone
            token = phone.waba.portfolio.connection.long_lived_token
            to = "".join(ch for ch in conversation.external_user_id if ch.isdigit())
            raw = client.send_whatsapp_text(
                phone.phone_number_id,
                token,
                to,
                reply,
            )
            messages = raw.get("messages") or []
            mid = (messages[0].get("id") if messages else "") or ""
        else:
            logger.warning("Auto-reply skipped: missing page/phone on conversation %s", conversation.pk)
            return
    except MetaAPIError:
        logger.exception("Failed to send auto-reply via Meta API")
        return

    Message.objects.create(
        conversation=conversation,
        direction=Message.DIRECTION_OUT,
        text=reply,
        meta_message_id=mid,
        status="sent",
        raw=raw or {"source": "rag_auto_reply"},
    )
    conversation.last_message_at = timezone.now()
    conversation.save(update_fields=["last_message_at", "updated_at"])


def _owner_user_id(conversation: Conversation) -> int | None:
    try:
        if conversation.page_id:
            return conversation.page.connection.user_id
        if conversation.whatsapp_phone_id:
            return conversation.whatsapp_phone.waba.portfolio.connection.user_id
    except Exception:  # noqa: BLE001
        logger.exception("Could not resolve owner for conversation %s", conversation.pk)
    return None
