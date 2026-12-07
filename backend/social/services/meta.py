"""Meta Graph API client for Facebook Login, Pages, and WhatsApp discovery."""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.utils import timezone

DEFAULT_SCOPES = (
    "pages_show_list,"
    "pages_messaging,"
    "pages_read_engagement,"
    "pages_manage_metadata,"
    "business_management"
)


class MetaAPIError(Exception):
    def __init__(self, message: str, status_code: int | None = None, payload: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload


def graph_base() -> str:
    version = getattr(settings, "META_GRAPH_VERSION", "v25.0")
    return f"https://graph.facebook.com/{version}"


def build_oauth_url(scopes: str = DEFAULT_SCOPES) -> str:
    version = getattr(settings, "META_GRAPH_VERSION", "v25.0")
    params = {
        "client_id": settings.META_APP_ID,
        "redirect_uri": settings.META_REDIRECT_URI,
        "scope": scopes,
        "response_type": "code",
    }
    return f"https://www.facebook.com/{version}/dialog/oauth?{urlencode(params)}"


class MetaClient:
    def __init__(self, session: requests.Session | None = None):
        self.session = session or requests.Session()
        self.base = graph_base()

    def _get(self, path: str, params: dict | None = None) -> dict:
        url = path if path.startswith("http") else f"{self.base}/{path.lstrip('/')}"
        response = self.session.get(url, params=params or {}, timeout=30)
        return self._handle(response)

    def _delete(self, path: str, params: dict | None = None) -> dict:
        url = path if path.startswith("http") else f"{self.base}/{path.lstrip('/')}"
        response = self.session.delete(url, params=params or {}, timeout=30)
        return self._handle(response)

    def _handle(self, response: requests.Response) -> dict:
        try:
            data = response.json()
        except ValueError:
            data = {"raw": response.text}
        if response.status_code >= 400 or (isinstance(data, dict) and "error" in data):
            error = data.get("error", {}) if isinstance(data, dict) else {}
            message = error.get("message") or response.text or "Meta API error"
            raise MetaAPIError(message, status_code=response.status_code, payload=data)
        return data if isinstance(data, dict) else {"data": data}

    def exchange_code_for_short_lived_token(self, code: str) -> dict:
        return self._get(
            "oauth/access_token",
            {
                "client_id": settings.META_APP_ID,
                "client_secret": settings.META_APP_SECRET,
                "redirect_uri": settings.META_REDIRECT_URI,
                "code": code,
            },
        )

    def exchange_for_long_lived_token(self, short_lived_token: str) -> dict:
        return self._get(
            "oauth/access_token",
            {
                "grant_type": "fb_exchange_token",
                "client_id": settings.META_APP_ID,
                "client_secret": settings.META_APP_SECRET,
                "fb_exchange_token": short_lived_token,
            },
        )

    def get_me(self, access_token: str) -> dict:
        return self._get(
            "me",
            {
                "fields": "id,name,picture",
                "access_token": access_token,
            },
        )

    def get_pages(self, access_token: str) -> list[dict]:
        data = self._get(
            "me/accounts",
            {
                "fields": "id,name,access_token,category,tasks,instagram_business_account",
                "access_token": access_token,
            },
        )
        return data.get("data") or []

    def get_businesses(self, access_token: str) -> list[dict]:
        try:
            data = self._get(
                "me/businesses",
                {
                    "fields": "id,name",
                    "access_token": access_token,
                },
            )
            return data.get("data") or []
        except MetaAPIError:
            # Permission or empty portfolio — discovery is best-effort for Assignment 1
            return []

    def get_owned_wabas(self, business_id: str, access_token: str) -> list[dict]:
        try:
            data = self._get(
                f"{business_id}/owned_whatsapp_business_accounts",
                {
                    "fields": "id,name",
                    "access_token": access_token,
                },
            )
            return data.get("data") or []
        except MetaAPIError:
            return []

    def get_client_wabas(self, business_id: str, access_token: str) -> list[dict]:
        try:
            data = self._get(
                f"{business_id}/client_whatsapp_business_accounts",
                {
                    "fields": "id,name",
                    "access_token": access_token,
                },
            )
            return data.get("data") or []
        except MetaAPIError:
            return []

    def get_phone_numbers(self, waba_id: str, access_token: str) -> list[dict]:
        try:
            data = self._get(
                f"{waba_id}/phone_numbers",
                {
                    "fields": (
                        "id,display_phone_number,verified_name,"
                        "quality_rating,code_verification_status"
                    ),
                    "access_token": access_token,
                },
            )
            return data.get("data") or []
        except MetaAPIError:
            return []

    def revoke_permissions(self, fb_user_id: str, access_token: str) -> dict:
        return self._delete(
            f"{fb_user_id}/permissions",
            {"access_token": access_token},
        )

    def _post(self, path: str, *, params: dict | None = None, json_body: dict | None = None, headers: dict | None = None) -> dict:
        url = path if path.startswith("http") else f"{self.base}/{path.lstrip('/')}"
        response = self.session.post(
            url,
            params=params or {},
            json=json_body,
            headers=headers,
            timeout=30,
        )
        return self._handle(response)

    def subscribe_page_apps(
        self,
        page_id: str,
        page_access_token: str,
        subscribed_fields: list[str] | None = None,
    ) -> dict:
        fields = subscribed_fields or [
            "messages",
            "messaging_postbacks",
            "message_deliveries",
            "message_reads",
            "message_echoes",
            "message_reactions",
        ]
        return self._post(
            f"{page_id}/subscribed_apps",
            params={"access_token": page_access_token},
            json_body={"subscribed_fields": fields},
        )

    def subscribe_waba_apps(self, waba_id: str, access_token: str) -> dict:
        return self._post(
            f"{waba_id}/subscribed_apps",
            headers={"Authorization": f"Bearer {access_token}"},
            json_body={},
        )

    def send_messenger_text(
        self, page_access_token: str, recipient_psid: str, text: str
    ) -> dict:
        return self._post(
            "me/messages",
            params={"access_token": page_access_token},
            json_body={
                "recipient": {"id": recipient_psid},
                "messaging_type": "RESPONSE",
                "message": {"text": text},
            },
        )

    def send_whatsapp_text(
        self,
        phone_number_id: str,
        access_token: str,
        to: str,
        text: str,
    ) -> dict:
        return self._post(
            f"{phone_number_id}/messages",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json_body={
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": to,
                "type": "text",
                "text": {"preview_url": False, "body": text},
            },
        )

    def discover_whatsapp_assets(self, access_token: str) -> list[dict]:
        """
        Return nested structure:
        [{business_id, name, wabas: [{id, name, phone_numbers: [...]}]}]
        """
        businesses = self.get_businesses(access_token)
        result = []
        for business in businesses:
            business_id = business.get("id")
            if not business_id:
                continue
            wabas_by_id: dict[str, dict] = {}
            for waba in self.get_owned_wabas(business_id, access_token):
                if waba.get("id"):
                    wabas_by_id[waba["id"]] = waba
            for waba in self.get_client_wabas(business_id, access_token):
                if waba.get("id"):
                    wabas_by_id[waba["id"]] = waba

            waba_payloads = []
            for waba in wabas_by_id.values():
                phones = self.get_phone_numbers(waba["id"], access_token)
                waba_payloads.append(
                    {
                        "id": waba["id"],
                        "name": waba.get("name") or "",
                        "phone_numbers": phones,
                    }
                )
            result.append(
                {
                    "id": business_id,
                    "name": business.get("name") or "",
                    "wabas": waba_payloads,
                }
            )
        return result


def token_expires_at(expires_in: int | None):
    if not expires_in:
        return None
    return timezone.now() + timedelta(seconds=int(expires_in))
