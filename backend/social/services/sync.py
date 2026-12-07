"""Persist Meta discovery results for a user connection."""

from __future__ import annotations

from django.db import transaction

from social.models import (
    BusinessPortfolio,
    FacebookConnection,
    FacebookPage,
    WhatsAppBusinessAccount,
    WhatsAppPhoneNumber,
)
from social.services.meta import MetaClient, token_expires_at


def _picture_url(me: dict) -> str:
    picture = me.get("picture") or {}
    if isinstance(picture, dict):
        data = picture.get("data") or {}
        return data.get("url") or ""
    return ""


@transaction.atomic
def connect_facebook_account(user, code: str, client: MetaClient | None = None) -> FacebookConnection:
    client = client or MetaClient()

    short = client.exchange_code_for_short_lived_token(code)
    short_token = short["access_token"]

    long_lived = client.exchange_for_long_lived_token(short_token)
    long_token = long_lived["access_token"]
    expires_at = token_expires_at(long_lived.get("expires_in"))

    me = client.get_me(long_token)
    pages = client.get_pages(long_token)
    businesses = client.discover_whatsapp_assets(long_token)

    connection, _ = FacebookConnection.objects.update_or_create(
        user=user,
        defaults={
            "fb_user_id": me["id"],
            "name": me.get("name") or "",
            "picture_url": _picture_url(me),
            "long_lived_token": long_token,
            "token_expires_at": expires_at,
        },
    )

    # Replace pages
    connection.pages.all().delete()
    for page in pages:
        FacebookPage.objects.create(
            connection=connection,
            page_id=page["id"],
            name=page.get("name") or "",
            category=page.get("category") or "",
            page_access_token=page.get("access_token") or "",
            tasks=page.get("tasks") or [],
            raw=page,
        )

    # Replace businesses / WABA / phones
    connection.businesses.all().delete()
    for business in businesses:
        portfolio = BusinessPortfolio.objects.create(
            connection=connection,
            business_id=business["id"],
            name=business.get("name") or "",
        )
        for waba in business.get("wabas") or []:
            waba_obj = WhatsAppBusinessAccount.objects.create(
                portfolio=portfolio,
                waba_id=waba["id"],
                name=waba.get("name") or "",
            )
            for phone in waba.get("phone_numbers") or []:
                WhatsAppPhoneNumber.objects.create(
                    waba=waba_obj,
                    phone_number_id=phone.get("id") or "",
                    display_phone_number=phone.get("display_phone_number") or "",
                    verified_name=phone.get("verified_name") or "",
                    quality_rating=phone.get("quality_rating") or "",
                    code_verification_status=phone.get("code_verification_status") or "",
                )

    return connection


@transaction.atomic
def refresh_facebook_connection(connection: FacebookConnection, client: MetaClient | None = None) -> FacebookConnection:
    client = client or MetaClient()
    token = connection.long_lived_token

    me = client.get_me(token)
    pages = client.get_pages(token)
    businesses = client.discover_whatsapp_assets(token)

    connection.fb_user_id = me["id"]
    connection.name = me.get("name") or ""
    connection.picture_url = _picture_url(me)
    connection.save(update_fields=["fb_user_id", "name", "picture_url", "updated_at"])

    connection.pages.all().delete()
    for page in pages:
        FacebookPage.objects.create(
            connection=connection,
            page_id=page["id"],
            name=page.get("name") or "",
            category=page.get("category") or "",
            page_access_token=page.get("access_token") or "",
            tasks=page.get("tasks") or [],
            raw=page,
        )

    connection.businesses.all().delete()
    for business in businesses:
        portfolio = BusinessPortfolio.objects.create(
            connection=connection,
            business_id=business["id"],
            name=business.get("name") or "",
        )
        for waba in business.get("wabas") or []:
            waba_obj = WhatsAppBusinessAccount.objects.create(
                portfolio=portfolio,
                waba_id=waba["id"],
                name=waba.get("name") or "",
            )
            for phone in waba.get("phone_numbers") or []:
                WhatsAppPhoneNumber.objects.create(
                    waba=waba_obj,
                    phone_number_id=phone.get("id") or "",
                    display_phone_number=phone.get("display_phone_number") or "",
                    verified_name=phone.get("verified_name") or "",
                    quality_rating=phone.get("quality_rating") or "",
                    code_verification_status=phone.get("code_verification_status") or "",
                )

    return connection


def disconnect_facebook_account(connection: FacebookConnection, client: MetaClient | None = None) -> None:
    client = client or MetaClient()
    try:
        client.revoke_permissions(connection.fb_user_id, connection.long_lived_token)
    except Exception:
        # Still clear local data even if Meta revoke fails
        pass
    connection.delete()


def subscribe_pages_for_connection(
    connection: FacebookConnection, client: MetaClient | None = None
) -> list[dict]:
    """Best-effort Page webhook subscription after connect/refresh."""
    client = client or MetaClient()
    results = []
    for page in connection.pages.all():
        try:
            meta = client.subscribe_page_apps(page.page_id, page.page_access_token)
            results.append({"page_id": page.page_id, "ok": True, "meta": meta})
        except Exception as exc:  # noqa: BLE001 — do not fail connect on subscribe errors
            results.append({"page_id": page.page_id, "ok": False, "error": str(exc)})
    return results

