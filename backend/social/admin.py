from django.contrib import admin

from .models import (
    BusinessPortfolio,
    FacebookConnection,
    FacebookPage,
    WhatsAppBusinessAccount,
    WhatsAppPhoneNumber,
)


class FacebookPageInline(admin.TabularInline):
    model = FacebookPage
    extra = 0
    readonly_fields = ("page_id", "name", "category")


class BusinessPortfolioInline(admin.TabularInline):
    model = BusinessPortfolio
    extra = 0
    readonly_fields = ("business_id", "name")


@admin.register(FacebookConnection)
class FacebookConnectionAdmin(admin.ModelAdmin):
    list_display = ("fb_user_id", "name", "user", "token_expires_at", "updated_at")
    search_fields = ("fb_user_id", "name", "user__email")
    inlines = [FacebookPageInline, BusinessPortfolioInline]


@admin.register(FacebookPage)
class FacebookPageAdmin(admin.ModelAdmin):
    list_display = ("name", "page_id", "category", "connection")
    search_fields = ("name", "page_id")


@admin.register(BusinessPortfolio)
class BusinessPortfolioAdmin(admin.ModelAdmin):
    list_display = ("name", "business_id", "connection")


@admin.register(WhatsAppBusinessAccount)
class WhatsAppBusinessAccountAdmin(admin.ModelAdmin):
    list_display = ("name", "waba_id", "portfolio")


@admin.register(WhatsAppPhoneNumber)
class WhatsAppPhoneNumberAdmin(admin.ModelAdmin):
    list_display = (
        "display_phone_number",
        "phone_number_id",
        "verified_name",
        "quality_rating",
        "waba",
    )
