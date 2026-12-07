from django.conf import settings
from django.urls import path
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny

from .models import Category, Product, Variant
from .services import list_active_categories, list_active_products


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class VariantSerializer(serializers.ModelSerializer):
    available = serializers.SerializerMethodField()

    class Meta:
        model = Variant
        fields = ("id", "size", "color", "unit_price", "available")

    def get_available(self, variant) -> bool:
        return variant.stock.quantity > 0


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer()
    variants = VariantSerializer(source="active_variants", many=True)
    currency = serializers.CharField(default="AZN")
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = (
            "id",
            "slug",
            "name",
            "description",
            "category",
            "image_url",
            "currency",
            "variants",
        )

    @extend_schema_field({"type": "string", "format": "uri", "nullable": True})
    def get_image_url(self, product):
        return (
            f"{settings.PUBLIC_BACKEND_ORIGIN}{product.image.url}"
            if product.image
            else None
        )


class CategoriesView(generics.ListAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return list_active_categories()


class ProductsView(generics.ListAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer

    @extend_schema(
        parameters=[OpenApiParameter("category", str, description="Category slug")]
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return list_active_products(self.request.query_params.get("category"))


class ProductView(generics.RetrieveAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return list_active_products()


urlpatterns = [
    path("categories/", CategoriesView.as_view()),
    path("products/", ProductsView.as_view()),
    path("products/<slug:slug>/", ProductView.as_view()),
]
