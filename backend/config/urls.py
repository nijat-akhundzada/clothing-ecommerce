from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from common.http import health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="api-docs"
    ),
    path("api/v1/auth/", include("apps.identity.api")),
    path("api/v1/", include("apps.catalog.api")),
    path("api/v1/", include("apps.catalog.wishlist")),
    path("api/v1/", include("apps.cart.api")),
    path("api/v1/", include("apps.orders.api")),
    path("api/v1/", include("apps.payments.api")),
]
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
