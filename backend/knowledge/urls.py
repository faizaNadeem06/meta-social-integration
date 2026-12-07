from django.urls import path

from knowledge.views import (
    KnowledgeChatView,
    KnowledgeDocumentDetailView,
    KnowledgeDocumentListCreateView,
    KnowledgeReprocessView,
)

urlpatterns = [
    path("knowledge/documents/", KnowledgeDocumentListCreateView.as_view()),
    path(
        "knowledge/documents/<int:document_id>/",
        KnowledgeDocumentDetailView.as_view(),
    ),
    path(
        "knowledge/documents/<int:document_id>/reprocess/",
        KnowledgeReprocessView.as_view(),
    ),
    path("knowledge/chat/", KnowledgeChatView.as_view()),
]
