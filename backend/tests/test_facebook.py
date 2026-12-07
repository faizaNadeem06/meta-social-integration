import json
import re
from urllib.parse import parse_qs, urlparse

import pytest
import responses
from django.conf import settings

from social.models import FacebookConnection, FacebookPage, WhatsAppPhoneNumber

GRAPH = f"https://graph.facebook.com/{settings.META_GRAPH_VERSION}"


def _qs(request):
    return {k: v[0] for k, v in parse_qs(urlparse(request.url).query).items()}


def _oauth_callback(request):
    params = _qs(request)
    if params.get("code") == "AUTH_CODE":
        body = {
            "access_token": "SHORT_TOKEN",
            "token_type": "bearer",
            "expires_in": 3600,
        }
        return (200, {"Content-Type": "application/json"}, json.dumps(body))
    if params.get("grant_type") == "fb_exchange_token":
        body = {
            "access_token": "LONG_TOKEN",
            "token_type": "bearer",
            "expires_in": 5184000,
        }
        return (200, {"Content-Type": "application/json"}, json.dumps(body))
    return (
        400,
        {"Content-Type": "application/json"},
        json.dumps({"error": {"message": "unexpected oauth"}}),
    )


def _mock_happy_path():
    responses.add_callback(
        responses.GET,
        f"{GRAPH}/oauth/access_token",
        callback=_oauth_callback,
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/me",
        json={
            "id": "fb-user-1",
            "name": "Phil Dunphy",
            "picture": {"data": {"url": "https://example.com/pic.jpg"}},
        },
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/me/accounts",
        json={
            "data": [
                {
                    "id": "page-1",
                    "name": "Phil dunphy from modern fam",
                    "category": "Public Figure",
                    "access_token": "PAGE_TOKEN_ABC123456",
                    "tasks": ["MANAGE", "MESSAGING"],
                }
            ]
        },
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/me/businesses",
        json={"data": [{"id": "biz-1", "name": "Phil Business"}]},
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/biz-1/owned_whatsapp_business_accounts",
        json={"data": [{"id": "waba-1", "name": "Test WABA"}]},
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/biz-1/client_whatsapp_business_accounts",
        json={"data": []},
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/waba-1/phone_numbers",
        json={
            "data": [
                {
                    "id": "phone-1",
                    "display_phone_number": "+1 555-0100",
                    "verified_name": "Phil Support",
                    "quality_rating": "GREEN",
                    "code_verification_status": "VERIFIED",
                }
            ]
        },
    )


def _mock_empty_discovery():
    responses.add_callback(
        responses.GET,
        f"{GRAPH}/oauth/access_token",
        callback=_oauth_callback,
    )
    responses.add(
        responses.GET,
        f"{GRAPH}/me",
        json={"id": "fb-user-2", "name": "Solo User", "picture": {"data": {"url": ""}}},
    )
    responses.add(responses.GET, f"{GRAPH}/me/accounts", json={"data": []})
    responses.add(responses.GET, f"{GRAPH}/me/businesses", json={"data": []})


@pytest.mark.django_db
def test_facebook_connect_url(auth_client):
    response = auth_client.get("/api/facebook/connect/")
    assert response.status_code == 200
    assert "facebook.com" in response.data["oauth_url"]
    assert settings.META_APP_ID in response.data["oauth_url"]
    assert "pages_show_list" in response.data["oauth_url"]


@pytest.mark.django_db
@responses.activate
def test_facebook_callback_happy_path(auth_client, user):
    _mock_happy_path()
    response = auth_client.post(
        "/api/facebook/callback/",
        {"code": "AUTH_CODE"},
        format="json",
    )
    assert response.status_code == 200, response.data
    assert response.data["connected"] is True
    assert response.data["connection"]["fb_user_id"] == "fb-user-1"
    assert len(response.data["connection"]["pages"]) == 1
    assert response.data["connection"]["pages"][0]["name"] == "Phil dunphy from modern fam"
    assert response.data["connection"]["businesses"][0]["wabas"][0]["phone_numbers"]

    assert FacebookConnection.objects.filter(user=user).count() == 1
    page = FacebookPage.objects.get(page_id="page-1")
    assert page.page_access_token == "PAGE_TOKEN_ABC123456"
    assert WhatsAppPhoneNumber.objects.filter(phone_number_id="phone-1").exists()


@pytest.mark.django_db
@responses.activate
def test_facebook_callback_empty_pages_and_waba(auth_client, user):
    _mock_empty_discovery()
    response = auth_client.post(
        "/api/facebook/callback/",
        {"code": "AUTH_CODE"},
        format="json",
    )
    assert response.status_code == 200
    assert response.data["connected"] is True
    assert response.data["connection"]["pages"] == []
    assert response.data["connection"]["businesses"] == []
    assert FacebookConnection.objects.filter(user=user, fb_user_id="fb-user-2").exists()


@pytest.mark.django_db
@responses.activate
def test_facebook_status_and_disconnect(auth_client, user):
    _mock_happy_path()
    auth_client.post("/api/facebook/callback/", {"code": "AUTH_CODE"}, format="json")

    status = auth_client.get("/api/facebook/status/")
    assert status.status_code == 200
    assert status.data["connected"] is True
    assert "page_access_token_preview" in status.data["connection"]["pages"][0]
    assert "PAGE_TOKEN_ABC123456" not in str(status.data)

    responses.add(
        responses.DELETE,
        re.compile(rf"{re.escape(GRAPH)}/fb-user-1/permissions.*"),
        json={"success": True},
    )
    disconnect = auth_client.delete("/api/facebook/disconnect/")
    assert disconnect.status_code == 200
    assert disconnect.data["connected"] is False
    assert FacebookConnection.objects.filter(user=user).count() == 0
