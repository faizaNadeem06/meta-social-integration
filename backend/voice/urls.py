from django.urls import path

from voice.views_twilio import TwilioStatusView, twilio_voice_webhook

urlpatterns = [
    path("voice/twilio/status/", TwilioStatusView.as_view()),
    path("voice/twilio/incoming/", twilio_voice_webhook),
]
