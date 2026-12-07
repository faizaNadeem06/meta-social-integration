from rest_framework import serializers

from .models import (
    BusinessPortfolio,
    FacebookConnection,
    FacebookPage,
    WhatsAppBusinessAccount,
    WhatsAppPhoneNumber,
)


class WhatsAppPhoneNumberSerializer(serializers.ModelSerializer):
    class Meta:
        model = WhatsAppPhoneNumber
        fields = (
            "id",
            "phone_number_id",
            "display_phone_number",
            "verified_name",
            "quality_rating",
            "code_verification_status",
        )


class WhatsAppBusinessAccountSerializer(serializers.ModelSerializer):
    phone_numbers = WhatsAppPhoneNumberSerializer(many=True, read_only=True)

    class Meta:
        model = WhatsAppBusinessAccount
        fields = ("id", "waba_id", "name", "phone_numbers")


class BusinessPortfolioSerializer(serializers.ModelSerializer):
    wabas = WhatsAppBusinessAccountSerializer(many=True, read_only=True)

    class Meta:
        model = BusinessPortfolio
        fields = ("id", "business_id", "name", "wabas")


class FacebookPageSerializer(serializers.ModelSerializer):
    has_page_token = serializers.SerializerMethodField()
    page_access_token_preview = serializers.SerializerMethodField()

    class Meta:
        model = FacebookPage
        fields = (
            "id",
            "page_id",
            "name",
            "category",
            "tasks",
            "has_page_token",
            "page_access_token_preview",
        )

    def get_has_page_token(self, obj: FacebookPage) -> bool:
        return bool(obj.page_access_token)

    def get_page_access_token_preview(self, obj: FacebookPage) -> str:
        token = obj.page_access_token or ""
        if len(token) <= 10:
            return "***" if token else ""
        return f"{token[:6]}...{token[-4:]}"


class FacebookConnectionSerializer(serializers.ModelSerializer):
    pages = FacebookPageSerializer(many=True, read_only=True)
    businesses = BusinessPortfolioSerializer(many=True, read_only=True)

    class Meta:
        model = FacebookConnection
        fields = (
            "id",
            "fb_user_id",
            "name",
            "picture_url",
            "token_expires_at",
            "created_at",
            "updated_at",
            "pages",
            "businesses",
        )


class FacebookCallbackSerializer(serializers.Serializer):
    code = serializers.CharField()
