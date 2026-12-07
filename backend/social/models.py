from django.conf import settings
from django.db import models


class FacebookConnection(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="facebook_connection",
    )
    fb_user_id = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=255, blank=True)
    picture_url = models.URLField(max_length=1024, blank=True)
    long_lived_token = models.TextField()
    token_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.name or self.fb_user_id} ({self.user_id})"


class FacebookPage(models.Model):
    connection = models.ForeignKey(
        FacebookConnection,
        on_delete=models.CASCADE,
        related_name="pages",
    )
    page_id = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=255)
    category = models.CharField(max_length=255, blank=True)
    page_access_token = models.TextField()
    tasks = models.JSONField(default=list, blank=True)
    raw = models.JSONField(default=dict, blank=True)

    class Meta:
        unique_together = ("connection", "page_id")

    def __str__(self) -> str:
        return self.name


class BusinessPortfolio(models.Model):
    connection = models.ForeignKey(
        FacebookConnection,
        on_delete=models.CASCADE,
        related_name="businesses",
    )
    business_id = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ("connection", "business_id")

    def __str__(self) -> str:
        return self.name or self.business_id


class WhatsAppBusinessAccount(models.Model):
    portfolio = models.ForeignKey(
        BusinessPortfolio,
        on_delete=models.CASCADE,
        related_name="wabas",
    )
    waba_id = models.CharField(max_length=64, db_index=True)
    name = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ("portfolio", "waba_id")

    def __str__(self) -> str:
        return self.name or self.waba_id


class WhatsAppPhoneNumber(models.Model):
    waba = models.ForeignKey(
        WhatsAppBusinessAccount,
        on_delete=models.CASCADE,
        related_name="phone_numbers",
    )
    phone_number_id = models.CharField(max_length=64, db_index=True)
    display_phone_number = models.CharField(max_length=64, blank=True)
    verified_name = models.CharField(max_length=255, blank=True)
    quality_rating = models.CharField(max_length=64, blank=True)
    code_verification_status = models.CharField(max_length=64, blank=True)

    class Meta:
        unique_together = ("waba", "phone_number_id")

    def __str__(self) -> str:
        return self.display_phone_number or self.phone_number_id
