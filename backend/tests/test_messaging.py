import hashlib
import hmac
import json

import pytest
import responses
from django.conf import settings
from django.test import Client

from messaging.models import Conversation, Message
from messaging.services.webhook_processor import process_webhook_payload
from social.models import (
    BusinessPortfolio,
    FacebookConnection,
    FacebookPage,
    WhatsAppBusinessAccount,
    WhatsAppPhoneNumber,
)

GRAPH = f"https://graph.facebook.com/{settings.META_GRAPH_VERSION}"


@pytest.fixture
def page_setup(db, user):
    connection = FacebookConnection.objects.create(
        user=user,
        fb_user_id="fb-1",
        name="Phil",
        long_lived_token="USER_TOKEN",
    )
    page = FacebookPage.objects.create(
        connection=connection,
        page_id="page-1",
        name="Test Page",
        page_access_token="PAGE_TOKEN",
    )
    return connection, page


@pytest.fixture
def wa_setup(db, user):
    connection = FacebookConnection.objects.create(
        user=user,
        fb_user_id="fb-wa",
        name="Phil",
        long_lived_token="USER_TOKEN",
    )
    biz = BusinessPortfolio.objects.create(
        connection=connection, business_id="biz-1", name="Biz"
    )
    waba = WhatsAppBusinessAccount.objects.create(
        portfolio=biz, waba_id="waba-1", name="WABA"
    )
    phone = WhatsAppPhoneNumber.objects.create(
        waba=waba,
        phone_number_id="phone-1",
        display_phone_number="+15550001111",
    )
    return connection, phone


def _sign(body: bytes) -> str:
    digest = hmac.new(
        settings.META_APP_SECRET.encode("utf-8"), body, hashlib.sha256
    ).hexdigest()
    return f"sha256={digest}"


@pytest.mark.django_db
def test_webhook_verify_challenge():
    client = Client()
    response = client.get(
        "/webhook",
        {
            "hub.mode": "subscribe",
            "hub.verify_token": settings.META_WEBHOOK_VERIFY_TOKEN,
            "hub.challenge": "12345",
        },
    )
    assert response.status_code == 200
    assert response.content.decode() == "12345"


@pytest.mark.django_db
def test_webhook_verify_rejects_bad_token():
    client = Client()
    response = client.get(
        "/webhook",
        {
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong",
            "hub.challenge": "12345",
        },
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_webhook_post_rejects_bad_signature(page_setup):
    client = Client()
    body = b'{"object":"page","entry":[]}'
    response = client.post(
        "/webhook",
        data=body,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256="sha256=deadbeef",
    )
    assert response.status_code == 403


@pytest.mark.django_db
def test_webhook_post_accepts_valid_signature(page_setup):
    client = Client()
    body = json.dumps({"object": "page", "entry": []}).encode()
    response = client.post(
        "/webhook",
        data=body,
        content_type="application/json",
        HTTP_X_HUB_SIGNATURE_256=_sign(body),
    )
    assert response.status_code == 200
    assert response.content.decode() == "EVENT_RECEIVED"


@pytest.mark.django_db
def test_process_messenger_inbound(page_setup):
    _, page = page_setup
    payload = {
        "object": "page",
        "entry": [
            {
                "id": page.page_id,
                "messaging": [
                    {
                        "sender": {"id": "PSID_1"},
                        "recipient": {"id": page.page_id},
                        "message": {"mid": "m_1", "text": "Hello page"},
                    }
                ],
            }
        ],
    }
    process_webhook_payload(payload)
    assert Conversation.objects.filter(external_user_id="PSID_1").count() == 1
    assert Message.objects.filter(meta_message_id="m_1", direction="in").count() == 1
    # dedupe
    process_webhook_payload(payload)
    assert Message.objects.filter(meta_message_id="m_1").count() == 1


@pytest.mark.django_db
def test_process_whatsapp_inbound(wa_setup):
    _, phone = wa_setup
    payload = {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": phone.phone_number_id},
                            "messages": [
                                {
                                    "from": "15551234567",
                                    "id": "wamid.1",
                                    "text": {"body": "Hi WA"},
                                }
                            ],
                        }
                    }
                ]
            }
        ],
    }
    process_webhook_payload(payload)
    assert Conversation.objects.filter(
        channel="whatsapp", external_user_id="15551234567"
    ).exists()
    assert Message.objects.filter(meta_message_id="wamid.1", text="Hi WA").exists()


@pytest.mark.django_db
@responses.activate
def test_send_messenger(auth_client, page_setup):
    _, page = page_setup
    responses.add(
        responses.POST,
        f"{GRAPH}/me/messages",
        json={"recipient_id": "PSID_9", "message_id": "m_out_1"},
    )
    response = auth_client.post(
        "/api/messages/send/",
        {
            "channel": "messenger",
            "page_id": page.page_id,
            "recipient_id": "PSID_9",
            "text": "Reply from app",
        },
        format="json",
    )
    assert response.status_code == 201, response.data
    assert response.data["message"]["direction"] == "out"
    assert Message.objects.filter(meta_message_id="m_out_1").exists()


@pytest.mark.django_db
@responses.activate
def test_enable_page_messaging(auth_client, page_setup):
    _, page = page_setup
    responses.add(
        responses.POST,
        f"{GRAPH}/{page.page_id}/subscribed_apps",
        json={"success": True},
    )
    response = auth_client.post(f"/api/pages/{page.page_id}/enable-messaging/")
    assert response.status_code == 200
    assert response.data["success"] is True


@pytest.mark.django_db
def test_list_conversations(auth_client, page_setup):
    _, page = page_setup
    conv = Conversation.objects.create(
        channel="messenger",
        page=page,
        external_user_id="PSID_2",
        display_name="User 2",
    )
    Message.objects.create(
        conversation=conv, direction="in", text="yo", meta_message_id="m_y"
    )
    response = auth_client.get("/api/conversations/", {"channel": "messenger"})
    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["external_user_id"] == "PSID_2"
