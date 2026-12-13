from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("django_prometheus.urls")),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/municipal/", include("apps.municipal.urls")),
    path("api/v1/complaints/", include("apps.complaints.urls")),
    path("api/v1/contributions/", include("apps.contributions.urls")),
    path("api/v1/rewards/", include("apps.rewards.urls")),
    path("api/v1/notifications/", include("apps.notifications.urls")),
    path("api/v1/bff/", include("apps.bff.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
