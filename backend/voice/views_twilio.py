"""
Twilio Programmable Voice + Media Streams stubs.

Trial accounts (especially some regions) often cannot use bidirectional Media Streams
or place unrestricted outbound/transfer calls. Prefer the browser voice agent at /voice
for local learning. Wire these endpoints when TWILIO_* credentials are available.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


@csrf_exempt
def twilio_voice_webhook(request):
    """Return TwiML that connects the call to a Media Stream WebSocket."""
    if request.method != "POST" and request.method != "GET":
        return HttpResponse(status=405)

    # Public WSS URL must be reachable by Twilio (ngrok / deployed host)
    stream_url = getattr(settings, "TWILIO_MEDIA_STREAM_URL", "") or ""
    if not stream_url:
        # Fallback: say a short message so the webhook is testable without streams
        twiml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            "<Say>AI voice agent media stream is not configured. "
            "Please use the browser voice agent, or set TWILIO_MEDIA_STREAM_URL.</Say>"
            "</Response>"
        )
        return HttpResponse(twiml, content_type="text/xml")

    twiml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        "<Connect>"
        f'<Stream url="{stream_url}" />'
        "</Connect>"
        "</Response>"
    )
    return HttpResponse(twiml, content_type="text/xml")


class TwilioStatusView(APIView):
    """Show whether Twilio env is configured (for UI / debugging)."""

    def get(self, request):
        sid = bool(getattr(settings, "TWILIO_ACCOUNT_SID", ""))
        token = bool(getattr(settings, "TWILIO_AUTH_TOKEN", ""))
        phone = bool(getattr(settings, "TWILIO_PHONE_NUMBER", ""))
        transfer = getattr(settings, "HUMAN_TRANSFER_NUMBER", "") or ""
        openai = bool(getattr(settings, "OPENAI_API_KEY", ""))
        return Response(
            {
                "twilio_configured": sid and token,
                "twilio_phone_configured": phone,
                "human_transfer_number_set": bool(transfer),
                "openai_realtime_ready": openai,
                "media_stream_url": getattr(settings, "TWILIO_MEDIA_STREAM_URL", "") or None,
                "notes": (
                    "Twilio trial accounts may block bidirectional Media Streams or "
                    "transfers in some regions. Use the browser WebSocket voice agent "
                    "for free local learning. Set OPENAI_API_KEY later for Realtime models."
                ),
            }
        )
