from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from messaging.models import Conversation, Message
from messaging.serializers import (
    ConversationSerializer,
    MessageSerializer,
    SendMessageSerializer,
)
from social.models import FacebookConnection, FacebookPage, WhatsAppPhoneNumber
from social.services.meta import MetaAPIError, MetaClient


def _user_pages(user):
    try:
        connection = user.facebook_connection
    except FacebookConnection.DoesNotExist:
        return FacebookPage.objects.none()
    return connection.pages.all()


def _user_phones(user):
    try:
        connection = user.facebook_connection
    except FacebookConnection.DoesNotExist:
        return WhatsAppPhoneNumber.objects.none()
    return WhatsAppPhoneNumber.objects.filter(
        waba__portfolio__connection=connection
    )


class ConversationListView(APIView):
    def get(self, request):
        pages = _user_pages(request.user)
        phones = _user_phones(request.user)
        qs = (
            Conversation.objects.filter(
                Q(page__in=pages) | Q(whatsapp_phone__in=phones)
            )
            .select_related("page", "whatsapp_phone")
            .order_by("-last_message_at", "-updated_at")
        )
        channel = request.query_params.get("channel")
        if channel in ("messenger", "whatsapp"):
            qs = qs.filter(channel=channel)
        page_id = request.query_params.get("page_id")
        if page_id:
            qs = qs.filter(page__page_id=page_id)
        phone_number_id = request.query_params.get("phone_number_id")
        if phone_number_id:
            qs = qs.filter(whatsapp_phone__phone_number_id=phone_number_id)
        return Response(ConversationSerializer(qs, many=True).data)


class ConversationMessagesView(APIView):
    def get(self, request, conversation_id: int):
        pages = _user_pages(request.user)
        phones = _user_phones(request.user)
        try:
            conversation = Conversation.objects.get(
                Q(page__in=pages) | Q(whatsapp_phone__in=phones),
                pk=conversation_id,
            )
        except Conversation.DoesNotExist:
            return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        messages = conversation.messages.order_by("created_at")
        return Response(
            {
                "conversation": ConversationSerializer(conversation).data,
                "messages": MessageSerializer(messages, many=True).data,
            }
        )


class SendMessageView(APIView):
    def post(self, request):
        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        client = MetaClient()

        if data["channel"] == "messenger":
            page = _user_pages(request.user).filter(page_id=data["page_id"]).first()
            if not page:
                return Response(
                    {"detail": "Page not found for this user."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            try:
                result = client.send_messenger_text(
                    page.page_access_token,
                    data["recipient_id"],
                    data["text"],
                )
            except MetaAPIError as exc:
                return Response(
                    {"detail": str(exc), "meta": exc.payload},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            mid = result.get("message_id") or ""
            conversation, _ = Conversation.objects.get_or_create(
                channel=Conversation.CHANNEL_MESSENGER,
                page=page,
                external_user_id=data["recipient_id"],
                defaults={"display_name": data["recipient_id"]},
            )
        else:
            phone = (
                _user_phones(request.user)
                .filter(phone_number_id=data["phone_number_id"])
                .select_related("waba__portfolio__connection")
                .first()
            )
            if not phone:
                return Response(
                    {"detail": "WhatsApp phone not found for this user."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            access_token = phone.waba.portfolio.connection.long_lived_token
            to = "".join(ch for ch in data["recipient_id"] if ch.isdigit())
            try:
                result = client.send_whatsapp_text(
                    phone.phone_number_id,
                    access_token,
                    to,
                    data["text"],
                )
            except MetaAPIError as exc:
                return Response(
                    {"detail": str(exc), "meta": exc.payload},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            messages = result.get("messages") or []
            mid = (messages[0].get("id") if messages else "") or ""
            conversation, _ = Conversation.objects.get_or_create(
                channel=Conversation.CHANNEL_WHATSAPP,
                whatsapp_phone=phone,
                external_user_id=to,
                defaults={"display_name": to},
            )

        msg = Message.objects.create(
            conversation=conversation,
            direction=Message.DIRECTION_OUT,
            text=data["text"],
            meta_message_id=mid,
            status="sent",
            raw=result,
        )
        conversation.last_message_at = timezone.now()
        conversation.save(update_fields=["last_message_at", "updated_at"])
        return Response(
            {
                "conversation": ConversationSerializer(conversation).data,
                "message": MessageSerializer(msg).data,
            },
            status=status.HTTP_201_CREATED,
        )


class EnablePageMessagingView(APIView):
    def post(self, request, page_id: str):
        page = _user_pages(request.user).filter(page_id=page_id).first()
        if not page:
            return Response(
                {"detail": "Page not found for this user."},
                status=status.HTTP_404_NOT_FOUND,
            )
        client = MetaClient()
        try:
            result = client.subscribe_page_apps(page.page_id, page.page_access_token)
        except MetaAPIError as exc:
            return Response(
                {"detail": str(exc), "meta": exc.payload},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"success": True, "meta": result, "page_id": page.page_id})


class EnableWhatsAppMessagingView(APIView):
    def post(self, request, waba_id: str):
        phone_qs = _user_phones(request.user).filter(waba__waba_id=waba_id)
        phone = phone_qs.select_related("waba__portfolio__connection").first()
        if not phone:
            return Response(
                {
                    "detail": (
                        "No WhatsApp phone for this WABA. Add a WABA/phone in Meta "
                        "Business Manager, then Refresh on Social Media."
                    )
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        token = phone.waba.portfolio.connection.long_lived_token
        client = MetaClient()
        try:
            result = client.subscribe_waba_apps(waba_id, token)
        except MetaAPIError as exc:
            return Response(
                {"detail": str(exc), "meta": exc.payload},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response({"success": True, "meta": result, "waba_id": waba_id})
