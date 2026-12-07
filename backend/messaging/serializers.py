from rest_framework import serializers

from messaging.models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = (
            "id",
            "direction",
            "text",
            "meta_message_id",
            "status",
            "created_at",
        )


class ConversationSerializer(serializers.ModelSerializer):
    page_id = serializers.CharField(source="page.page_id", read_only=True, default=None)
    page_name = serializers.CharField(source="page.name", read_only=True, default=None)
    phone_number_id = serializers.CharField(
        source="whatsapp_phone.phone_number_id", read_only=True, default=None
    )
    display_phone_number = serializers.CharField(
        source="whatsapp_phone.display_phone_number", read_only=True, default=None
    )
    last_message_preview = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = (
            "id",
            "channel",
            "external_user_id",
            "display_name",
            "page_id",
            "page_name",
            "phone_number_id",
            "display_phone_number",
            "last_message_at",
            "last_message_preview",
            "created_at",
        )

    def get_last_message_preview(self, obj: Conversation) -> str:
        msg = obj.messages.order_by("-created_at").first()
        if not msg:
            return ""
        return (msg.text or "")[:120]


class SendMessageSerializer(serializers.Serializer):
    channel = serializers.ChoiceField(choices=["messenger", "whatsapp"])
    text = serializers.CharField(max_length=2000)
    recipient_id = serializers.CharField(max_length=128)
    page_id = serializers.CharField(required=False, allow_blank=True)
    phone_number_id = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["channel"] == "messenger" and not attrs.get("page_id"):
            raise serializers.ValidationError({"page_id": "Required for messenger."})
        if attrs["channel"] == "whatsapp" and not attrs.get("phone_number_id"):
            raise serializers.ValidationError(
                {"phone_number_id": "Required for whatsapp."}
            )
        return attrs
