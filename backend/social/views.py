from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import FacebookConnection
from .serializers import FacebookCallbackSerializer, FacebookConnectionSerializer
from .services.meta import MetaAPIError, build_oauth_url
from .services.sync import (
    connect_facebook_account,
    disconnect_facebook_account,
    refresh_facebook_connection,
    subscribe_pages_for_connection,
)


class FacebookConnectView(APIView):
    """Return the Meta OAuth dialog URL for the current user."""

    def get(self, request):
        return Response({"oauth_url": build_oauth_url()})


class FacebookCallbackView(APIView):
    """Exchange authorization code and persist Pages / WABA discovery."""

    def post(self, request):
        serializer = FacebookCallbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        code = serializer.validated_data["code"]
        try:
            connection = connect_facebook_account(request.user, code)
        except MetaAPIError as exc:
            return Response(
                {"detail": str(exc), "meta": exc.payload},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except KeyError as exc:
            return Response(
                {"detail": f"Unexpected Meta response missing {exc}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        subscribe_pages_for_connection(connection)
        connection = FacebookConnection.objects.prefetch_related(
            "pages",
            "businesses__wabas__phone_numbers",
        ).get(pk=connection.pk)
        return Response(
            {
                "connected": True,
                "connection": FacebookConnectionSerializer(connection).data,
            },
            status=status.HTTP_200_OK,
        )


class FacebookStatusView(APIView):
    def get(self, request):
        try:
            connection = (
                FacebookConnection.objects.prefetch_related(
                    "pages",
                    "businesses__wabas__phone_numbers",
                )
                .get(user=request.user)
            )
        except FacebookConnection.DoesNotExist:
            return Response({"connected": False, "connection": None})
        return Response(
            {
                "connected": True,
                "connection": FacebookConnectionSerializer(connection).data,
            }
        )


class FacebookRefreshView(APIView):
    def post(self, request):
        try:
            connection = FacebookConnection.objects.get(user=request.user)
        except FacebookConnection.DoesNotExist:
            return Response(
                {"detail": "Facebook is not connected."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            connection = refresh_facebook_connection(connection)
        except MetaAPIError as exc:
            return Response(
                {"detail": str(exc), "meta": exc.payload},
                status=status.HTTP_400_BAD_REQUEST,
            )
        subscribe_pages_for_connection(connection)
        connection = (
            FacebookConnection.objects.prefetch_related(
                "pages",
                "businesses__wabas__phone_numbers",
            ).get(pk=connection.pk)
        )
        return Response(
            {
                "connected": True,
                "connection": FacebookConnectionSerializer(connection).data,
            }
        )


class FacebookDisconnectView(APIView):
    def delete(self, request):
        try:
            connection = FacebookConnection.objects.get(user=request.user)
        except FacebookConnection.DoesNotExist:
            return Response({"connected": False})
        disconnect_facebook_account(connection)
        return Response({"connected": False})
