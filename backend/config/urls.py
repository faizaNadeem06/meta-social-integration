from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from messaging.views_webhook import meta_webhook

urlpatterns = [
    path("admin/", admin.site.urls),
    path("webhook", meta_webhook, name="meta-webhook"),
    path("webhook/", meta_webhook, name="meta-webhook-slash"),
    path("api/auth/", include("accounts.urls")),
    path("api/facebook/", include("social.urls")),
    path("api/", include("messaging.urls")),
    path("api/", include("knowledge.urls")),
    path("api/", include("voice.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
