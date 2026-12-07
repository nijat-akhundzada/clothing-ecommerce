from decimal import Decimal

from django.urls import path
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.response import Response

from apps.catalog.api import public_image_url
from apps.catalog.services import is_sellable
from common.serializers import StrictSerializer

from .services import add_item, read_cart, remove_item, set_item


class QuantitySerializer(StrictSerializer):
    quantity = serializers.IntegerField(min_value=1, max_value=99)

    def to_internal_value(self, data):
        if (
            isinstance(data, dict)
            and "quantity" in data
            and type(data["quantity"]) is not int
        ):
            raise serializers.ValidationError({"quantity": ["Enter a whole number."]})
        return super().to_internal_value(data)


class CartItemSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    product_name = serializers.CharField(source="variant.product.name")
    size = serializers.CharField(source="variant.size")
    color = serializers.CharField(source="variant.color")
    quantity = serializers.IntegerField()
    unit_price = serializers.DecimalField(
        source="variant.unit_price", max_digits=12, decimal_places=2
    )
    line_total = serializers.SerializerMethodField()
    available = serializers.SerializerMethodField()
    image_url = serializers.SerializerMethodField()

    def get_image_url(self, item) -> str | None:
        return public_image_url(item.variant.product.image)

    def get_line_total(self, item) -> str:
        return format(item.variant.unit_price * item.quantity, ".2f")

    def get_available(self, item) -> bool:
        return (
            is_sellable(item.variant) and item.variant.stock.quantity >= item.quantity
        )


class CartSerializer(serializers.Serializer):
    items = CartItemSerializer(many=True)
    total = serializers.CharField()
    currency = serializers.CharField()


def cart_response(items):
    total = sum(
        (item.variant.unit_price * item.quantity for item in items), Decimal("0")
    )
    return Response(
        CartSerializer(
            {"items": items, "total": format(total, ".2f"), "currency": "AZN"}
        ).data
    )


class CartView(generics.GenericAPIView):
    serializer_class = CartSerializer

    def get(self, request):
        return cart_response(read_cart(request.user))


class CartItemView(generics.GenericAPIView):
    serializer_class = QuantitySerializer

    @extend_schema(responses={200: CartSerializer})
    def put(self, request, variant_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return cart_response(
            set_item(request.user, variant_id, serializer.validated_data["quantity"])
        )

    @extend_schema(responses={200: CartSerializer})
    def post(self, request, variant_id):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return cart_response(
            add_item(request.user, variant_id, serializer.validated_data["quantity"])
        )

    @extend_schema(responses={204: None})
    def delete(self, request, variant_id):
        remove_item(request.user, variant_id)
        return Response(status=204)


urlpatterns = [
    path("cart/", CartView.as_view()),
    path("cart/items/<int:variant_id>/", CartItemView.as_view()),
]
