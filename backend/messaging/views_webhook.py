import hashlib
import hmac
import json
import logging
import threading

from django.conf import settings
from django.http import HttpResponse, HttpResponseForbidden
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from messaging.services.webhook_processor import process_webhook_payload

logger = logging.getLogger(__name__)


def _verify_signature(raw_body: bytes, signature_header: str | None) -> bool:
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = hmac.new(
        settings.META_APP_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    received = signature_header[7:]
    return hmac.compare_digest(expected, received)


@csrf_exempt
@require_http_methods(["GET", "POST"])
def meta_webhook(request):
    if request.method == "GET":
        mode = request.GET.get("hub.mode")
        token = request.GET.get("hub.verify_token")
        challenge = request.GET.get("hub.challenge")
        if mode == "subscribe" and token == settings.META_WEBHOOK_VERIFY_TOKEN:
            return HttpResponse(challenge or "", content_type="text/plain")
        return HttpResponseForbidden("Verification failed")

    raw_body = getattr(request, "_body", None) or request.body
    signature = request.headers.get("X-Hub-Signature-256") or request.META.get(
        "HTTP_X_HUB_SIGNATURE_256"
    )
    if not _verify_signature(raw_body, signature):
        logger.warning("Webhook signature mismatch")
        return HttpResponseForbidden("Invalid signature")

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return HttpResponseForbidden("Invalid JSON")

    # Acknowledge Meta immediately (<5s), process in background
    thread = threading.Thread(
        target=_safe_process,
        args=(payload,),
        daemon=True,
    )
    thread.start()
    return HttpResponse("EVENT_RECEIVED", content_type="text/plain")


def _safe_process(payload: dict) -> None:
    try:
        process_webhook_payload(payload)
    except Exception:
        logger.exception("Failed to process webhook payload")
