from django.urls import path

from messaging.views import (
    ConversationListView,
    ConversationMessagesView,
    EnablePageMessagingView,
    EnableWhatsAppMessagingView,
    SendMessageView,
)

urlpatterns = [
    path("conversations/", ConversationListView.as_view(), name="conversation-list"),
    path(
        "conversations/<int:conversation_id>/messages/",
        ConversationMessagesView.as_view(),
        name="conversation-messages",
    ),
    path("messages/send/", SendMessageView.as_view(), name="message-send"),
    path(
        "pages/<str:page_id>/enable-messaging/",
        EnablePageMessagingView.as_view(),
        name="enable-page-messaging",
    ),
    path(
        "waba/<str:waba_id>/enable-messaging/",
        EnableWhatsAppMessagingView.as_view(),
        name="enable-waba-messaging",
    ),
]
