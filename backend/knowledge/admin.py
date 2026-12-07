from django.contrib import admin

from knowledge.models import KnowledgeDocument


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ("id", "filename", "user", "status", "chunk_count", "uploaded_at")
    list_filter = ("status",)
    search_fields = ("filename", "user__email")
