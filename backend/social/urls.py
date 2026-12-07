from django.urls import path

from .views import (
    FacebookCallbackView,
    FacebookConnectView,
    FacebookDisconnectView,
    FacebookRefreshView,
    FacebookStatusView,
)

urlpatterns = [
    path("connect/", FacebookConnectView.as_view(), name="facebook-connect"),
    path("callback/", FacebookCallbackView.as_view(), name="facebook-callback"),
    path("status/", FacebookStatusView.as_view(), name="facebook-status"),
    path("refresh/", FacebookRefreshView.as_view(), name="facebook-refresh"),
    path("disconnect/", FacebookDisconnectView.as_view(), name="facebook-disconnect"),
]
