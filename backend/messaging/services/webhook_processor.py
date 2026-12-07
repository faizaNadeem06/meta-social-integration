"""Parse Meta webhook payloads into Conversation / Message rows."""

from __future__ import annotations

import logging

from django.db import IntegrityError, transaction
from django.utils import timezone

from messaging.models import Conversation, Message
from social.models import FacebookPage, WhatsAppPhoneNumber

logger = logging.getLogger(__name__)


def process_webhook_payload(payload: dict) -> None:
    obj = payload.get("object")
    if obj in ("page", "instagram"):
        _process_page_payload(payload)
    elif obj == "whatsapp_business_account":
        _process_whatsapp_payload(payload)


def _process_page_payload(payload: dict) -> None:
    for entry in payload.get("entry") or []:
        page_id = str(entry.get("id") or "")
        for event in entry.get("messaging") or []:
            message = event.get("message") or {}
            if not message:
                continue
            mid = message.get("mid") or ""
            text = message.get("text") or ""
            is_echo = bool(message.get("is_echo"))
            sender_id = str((event.get("sender") or {}).get("id") or "")
            recipient_id = str((event.get("recipient") or {}).get("id") or "")

            if is_echo:
                # Page → user; external user is recipient
                external_user_id = recipient_id
                direction = Message.DIRECTION_OUT
                lookup_page_id = sender_id or page_id
            else:
                external_user_id = sender_id
                direction = Message.DIRECTION_IN
                lookup_page_id = recipient_id or page_id

            if not external_user_id or not lookup_page_id:
                continue

            page = FacebookPage.objects.filter(page_id=lookup_page_id).first()
            if not page:
                logger.warning("No FacebookPage for page_id=%s", lookup_page_id)
                continue

            _upsert_message(
                channel=Conversation.CHANNEL_MESSENGER,
                page=page,
                whatsapp_phone=None,
                external_user_id=external_user_id,
                direction=direction,
                text=text,
                meta_message_id=mid,
                raw=event,
            )


def _process_whatsapp_payload(payload: dict) -> None:
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            metadata = value.get("metadata") or {}
            phone_number_id = str(metadata.get("phone_number_id") or "")
            if not phone_number_id:
                continue

            phone = WhatsAppPhoneNumber.objects.filter(
                phone_number_id=phone_number_id
            ).first()
            if not phone:
                logger.warning(
                    "No WhatsAppPhoneNumber for phone_number_id=%s", phone_number_id
                )
                # Still skip statuses/messages if phone not linked in our DB
                continue

            for msg in value.get("messages") or []:
                from_id = str(msg.get("from") or "")
                mid = msg.get("id") or ""
                text = ((msg.get("text") or {}).get("body")) or ""
                if not from_id:
                    continue
                _upsert_message(
                    channel=Conversation.CHANNEL_WHATSAPP,
                    page=None,
                    whatsapp_phone=phone,
                    external_user_id=from_id,
                    direction=Message.DIRECTION_IN,
                    text=text,
                    meta_message_id=mid,
                    raw=msg,
                )

            for status in value.get("statuses") or []:
                mid = status.get("id") or ""
                status_value = status.get("status") or ""
                if not mid:
                    continue
                Message.objects.filter(meta_message_id=mid).update(status=status_value)


def _upsert_message(
    *,
    channel: str,
    page: FacebookPage | None,
    whatsapp_phone: WhatsAppPhoneNumber | None,
    external_user_id: str,
    direction: str,
    text: str,
    meta_message_id: str,
    raw: dict,
) -> None:
    conversation = None
    with transaction.atomic():
        if meta_message_id and Message.objects.filter(meta_message_id=meta_message_id).exists():
            return

        lookup = {
            "channel": channel,
            "external_user_id": external_user_id,
        }
        if channel == Conversation.CHANNEL_MESSENGER:
            lookup["page"] = page
            defaults = {"display_name": external_user_id}
        else:
            lookup["whatsapp_phone"] = whatsapp_phone
            defaults = {"display_name": external_user_id}

        conversation, _ = Conversation.objects.get_or_create(**lookup, defaults=defaults)
        now = timezone.now()
        try:
            Message.objects.create(
                conversation=conversation,
                direction=direction,
                text=text,
                meta_message_id=meta_message_id or "",
                status="",
                raw=raw or {},
            )
        except IntegrityError:
            return

        conversation.last_message_at = now
        conversation.save(update_fields=["last_message_at", "updated_at"])

    # RAG auto-reply outside the inbound transaction (may call Meta / Ollama)
    if conversation is not None and direction == Message.DIRECTION_IN and (text or "").strip():
        try:
            from messaging.services.auto_reply import maybe_auto_reply

            maybe_auto_reply(
                conversation=conversation,
                inbound_text=text,
                direction=direction,
            )
        except Exception:  # noqa: BLE001
            logger.exception("Auto-reply failed for conversation %s", conversation.pk)
