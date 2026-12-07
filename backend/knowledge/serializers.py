from rest_framework import serializers

from knowledge.models import KnowledgeDocument


class KnowledgeDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeDocument
        fields = (
            "id",
            "filename",
            "status",
            "error",
            "chunk_count",
            "uploaded_at",
            "updated_at",
        )
        read_only_fields = fields


class KnowledgeChatSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=4000)
