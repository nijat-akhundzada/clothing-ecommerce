from django.conf import settings
from django.urls import path
from drf_spectacular.utils import extend_schema, extend_schema_field
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Category, Product, ProductImage, Variant
from .services import list_active_categories, list_active_products


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug", "is_featured", "collection_message")


class VariantSerializer(serializers.ModelSerializer):
    available = serializers.SerializerMethodField()

    class Meta:
        model = Variant
        fields = ("id", "size", "color", "unit_price", "available")

    def get_available(self, variant) -> bool:
        return variant.stock.quantity > 0


def public_image_url(image):
    return f"{settings.PUBLIC_BACKEND_ORIGIN}{image.url}" if image else None


class GalleryImageSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ProductImage
        fields = ("id", "url", "alt_text")

    def get_url(self, image) -> str:
        return public_image_url(image.image)


class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer()
    images = GalleryImageSerializer(many=True)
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
            "images",
            "is_featured",
        )

    @extend_schema_field({"type": "string", "format": "uri", "nullable": True})
    def get_image_url(self, product):
        return public_image_url(product.image)


class CategoriesView(generics.ListAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return list_active_categories()


class CatalogFilters(serializers.Serializer):
    search = serializers.CharField(max_length=120, required=False, allow_blank=True)
    category = serializers.SlugField(max_length=120, required=False)
    size = serializers.CharField(max_length=16, required=False)
    color = serializers.CharField(max_length=32, required=False)
    min_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False
    )
    max_price = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=0, required=False
    )
    availability = serializers.BooleanField(required=False)
    featured = serializers.BooleanField(required=False)
    sort = serializers.ChoiceField(
        choices=["newest", "price_asc", "price_desc"], required=False
    )

    def validate(self, attrs):
        if {"min_price", "max_price"} <= attrs.keys() and attrs["min_price"] > attrs[
            "max_price"
        ]:
            raise serializers.ValidationError(
                {"max_price": "Maximum price must be at least the minimum."}
            )
        return attrs


class ProductsView(generics.ListAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer

    @extend_schema(parameters=[CatalogFilters])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        filters = CatalogFilters(data=self.request.query_params.dict())
        filters.is_valid(raise_exception=True)
        return list_active_products(
            filters.validated_data.get("category"), filters=filters.validated_data
        )


class ProductView(generics.RetrieveAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return list_active_products()


class FacetSerializer(serializers.Serializer):
    sizes = serializers.ListField(child=serializers.CharField())
    colors = serializers.ListField(child=serializers.CharField())


class FacetsView(generics.GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = FacetSerializer

    def get(self, request):
        variants = Variant.objects.filter(
            is_active=True, product__is_active=True, product__category__is_active=True
        )
        return Response(
            {
                "sizes": list(
                    variants.order_by("size").values_list("size", flat=True).distinct()
                ),
                "colors": list(
                    variants.order_by("color")
                    .values_list("color", flat=True)
                    .distinct()
                ),
            }
        )


urlpatterns = [
    path("catalog/facets/", FacetsView.as_view()),
    path("categories/", CategoriesView.as_view()),
    path("products/", ProductsView.as_view()),
    path("products/<slug:slug>/", ProductView.as_view()),
]
