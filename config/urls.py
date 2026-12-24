"""Root URL configuration for BusinessHub."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from wagtail import urls as wagtail_urls
from wagtail.admin import urls as wagtailadmin_urls
from wagtail.documents import urls as wagtaildocs_urls

urlpatterns = [
    path("admin/", admin.site.urls),
    path("cms/", include(wagtailadmin_urls)),
    path("documents/", include(wagtaildocs_urls)),
    path("accounts/", include("apps.accounts.urls")),
    path("portal/requests/", include("apps.requests.portal_urls")),
    path("portal/", include("apps.members.portal_urls")),
    path("staff/dashboard/", include("apps.dashboard.urls")),
    path("staff/locations/", include("apps.locations.urls")),
    path("staff/requests/", include("apps.requests.staff_urls")),
    path("staff/members/", include("apps.members.staff_urls")),
    path("staff/", include("apps.staff.urls")),
    path("", include("apps.core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

urlpatterns += [
    path("", include(wagtail_urls)),
]
