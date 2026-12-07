import re

from django.urls import path
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.response import Response

from common.serializers import StrictSerializer

from .models import Order, OrderItem, PaymentMethod
from .services import cancel_order, checkout, list_customer_orders


class ContactField(serializers.CharField):
    def to_internal_value(self, data):
        if not isinstance(data, str):
            self.fail("invalid")
        return super().to_internal_value(data)


class RecipientSerializer(StrictSerializer):
    recipient_name = ContactField(max_length=120)
    phone = ContactField(max_length=32)
    address = ContactField(max_length=500)

    payment_method = serializers.ChoiceField(
        choices=PaymentMethod, default=PaymentMethod.OFFLINE
    )
    checkout_key = serializers.UUIDField(required=False)

    def validate(self, attrs):
        if (
            attrs["payment_method"] == PaymentMethod.UNITED_PAYMENT
            and "checkout_key" not in attrs
        ):
            raise serializers.ValidationError(
                {"checkout_key": "Provide a checkout key for online payment only."}
            )
        return attrs

    def validate_phone(self, value):
        if (
            not re.fullmatch(r"[0-9 ()+\-]+", value)
            or not 7 <= sum(char.isdigit() for char in value) <= 15
        ):
            raise serializers.ValidationError(
                "Enter a phone number with 7 to 15 digits."
            )
        return value


class CancelSerializer(StrictSerializer):
    pass


class OrderItemSerializer(serializers.ModelSerializer):
    variant_id = serializers.IntegerField()

    class Meta:
        model = OrderItem
        fields = (
            "variant_id",
            "product_name",
            "size",
            "color",
            "unit_price",
            "quantity",
            "line_total",
        )


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)
    payment_status = serializers.SerializerMethodField()

    def get_payment_status(self, order) -> str | None:
        payment = getattr(order, "payment", None)
        return payment.status if payment else None

    class Meta:
        model = Order
        fields = (
            "id",
            "status",
            "payment_method",
            "payment_status",
            "recipient_name",
            "phone",
            "address",
            "total",
            "currency",
            "created_at",
            "items",
        )


class CheckoutView(generics.GenericAPIView):
    serializer_class = RecipientSerializer

    @extend_schema(responses={201: OrderSerializer})
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        method, key = data.pop("payment_method"), data.pop("checkout_key", None)
        order = checkout(request.user, data, payment_method=method, checkout_key=key)
        return Response(OrderSerializer(order).data, status=201)


class OrdersView(generics.ListAPIView):
    serializer_class = OrderSerializer

    def get_queryset(self):
        return list_customer_orders(self.request.user)


class OrderView(generics.RetrieveAPIView):
    serializer_class = OrderSerializer

    def get_queryset(self):
        return list_customer_orders(self.request.user)


class CancelView(generics.GenericAPIView):
    serializer_class = CancelSerializer

    @extend_schema(responses={200: OrderSerializer})
    def post(self, request, pk):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(OrderSerializer(cancel_order(request.user, pk)).data)


urlpatterns = [
    path("orders/checkout/", CheckoutView.as_view()),
    path("orders/", OrdersView.as_view()),
    path("orders/<int:pk>/", OrderView.as_view()),
    path("orders/<int:pk>/cancel/", CancelView.as_view()),
]
