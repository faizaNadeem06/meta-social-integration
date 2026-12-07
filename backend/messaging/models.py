from django.db import models

from social.models import FacebookPage, WhatsAppPhoneNumber


class Conversation(models.Model):
    CHANNEL_MESSENGER = "messenger"
    CHANNEL_WHATSAPP = "whatsapp"
    CHANNEL_CHOICES = [
        (CHANNEL_MESSENGER, "Messenger"),
        (CHANNEL_WHATSAPP, "WhatsApp"),
    ]

    channel = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    page = models.ForeignKey(
        FacebookPage,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="conversations",
    )
    whatsapp_phone = models.ForeignKey(
        WhatsAppPhoneNumber,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="conversations",
    )
    # Messenger PSID or WhatsApp customer phone (digits)
    external_user_id = models.CharField(max_length=128, db_index=True)
    display_name = models.CharField(max_length=255, blank=True)
    last_message_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["channel", "page", "external_user_id"],
                name="uniq_messenger_conversation",
                condition=models.Q(channel="messenger"),
            ),
            models.UniqueConstraint(
                fields=["channel", "whatsapp_phone", "external_user_id"],
                name="uniq_whatsapp_conversation",
                condition=models.Q(channel="whatsapp"),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.channel}:{self.external_user_id}"


class Message(models.Model):
    DIRECTION_IN = "in"
    DIRECTION_OUT = "out"
    DIRECTION_CHOICES = [
        (DIRECTION_IN, "Inbound"),
        (DIRECTION_OUT, "Outbound"),
    ]

    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    direction = models.CharField(max_length=8, choices=DIRECTION_CHOICES)
    text = models.TextField(blank=True)
    meta_message_id = models.CharField(max_length=256, blank=True, db_index=True)
    status = models.CharField(max_length=64, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["meta_message_id"],
                name="uniq_meta_message_id",
                condition=~models.Q(meta_message_id=""),
            ),
        ]

    def __str__(self) -> str:
        return f"{self.direction} {self.meta_message_id or self.pk}"
