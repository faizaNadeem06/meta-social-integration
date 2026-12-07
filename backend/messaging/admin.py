from django.contrib import admin

from messaging.models import Conversation, Message


class MessageInline(admin.TabularInline):
    model = Message
    extra = 0
    readonly_fields = ("direction", "text", "meta_message_id", "status", "created_at")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "channel",
        "external_user_id",
        "page",
        "whatsapp_phone",
        "last_message_at",
    )
    list_filter = ("channel",)
    search_fields = ("external_user_id", "display_name")
    inlines = [MessageInline]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "conversation", "direction", "text", "meta_message_id", "created_at")
    list_filter = ("direction",)
    search_fields = ("meta_message_id", "text")
