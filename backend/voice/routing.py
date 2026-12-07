from django.urls import path

from voice.consumers import VoiceAgentConsumer

websocket_urlpatterns = [
    path("ws/voice/", VoiceAgentConsumer.as_asgi()),
]
