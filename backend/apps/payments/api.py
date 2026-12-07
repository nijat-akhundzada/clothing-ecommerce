from django.conf import settings
from django.urls import path
from django.utils.decorators import method_decorator
from django.views.decorators.debug import sensitive_post_parameters
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from common.serializers import StrictSerializer

from .configuration import https_origin
from .models import Payment, PaymentStatus
from .returns import MAX_ENCODED_RETURN
from .services import (
    payment_for_order,
    poll_payment,
    reconcile_browser_return,
    reconcile_payment,
    start_payment,
)


class OptionsSerializer(serializers.Serializer):
    united_payment_enabled = serializers.BooleanField()


class OptionsView(generics.GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = OptionsSerializer

    def get(self, request):
        return Response({"united_payment_enabled": settings.UNITED_PAYMENT is not None})


class PaymentSerializer(serializers.ModelSerializer):
    checkout_url = serializers.SerializerMethodField()
    order_status = serializers.CharField(source="order.status", read_only=True)
    transaction_reference = serializers.SerializerMethodField()

    def get_transaction_reference(self, payment) -> str | None:
        return (
            str(payment.transaction_id) if payment.transaction_id is not None else None
        )

    class Meta:
        model = Payment
        fields = (
            "order_id",
            "order_status",
            "status",
            "amount",
            "currency",
            "checkout_url",
            "transaction_reference",
        )

    def get_checkout_url(self, payment) -> str | None:
        config = settings.UNITED_PAYMENT
        if (
            config
            and payment.status == PaymentStatus.PENDING
            and payment.checkout_url
            and https_origin(payment.checkout_url) in config.hosted_origins
        ):
            return payment.checkout_url
        return None


class PaymentView(generics.GenericAPIView):
    serializer_class = PaymentSerializer

    def get(self, request, order_id: int):
        return Response(
            self.get_serializer(payment_for_order(order_id, request.user)).data
        )

    @extend_schema(request=None)
    def post(self, request, order_id: int):
        return Response(self.get_serializer(start_payment(request.user, order_id)).data)


class VerifyPaymentView(generics.GenericAPIView):
    serializer_class = PaymentSerializer

    @extend_schema(request=None)
    def post(self, request, order_id: int):
        return Response(
            self.get_serializer(reconcile_payment(order_id, user=request.user)).data
        )


class PollPaymentView(generics.GenericAPIView):
    serializer_class = PaymentSerializer

    @extend_schema(request=None)
    def post(self, request, order_id: int):
        return Response(self.get_serializer(poll_payment(request.user, order_id)).data)


class ReturnSerializer(StrictSerializer):
    up = serializers.CharField(
        max_length=MAX_ENCODED_RETURN, trim_whitespace=False, write_only=True
    )


@method_decorator(sensitive_post_parameters(), name="dispatch")
class PaymentReturnView(generics.GenericAPIView):
    serializer_class = ReturnSerializer

    @extend_schema(responses={200: PaymentSerializer})
    def post(self, request, order_id: int):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = reconcile_browser_return(
            request.user, order_id, serializer.validated_data["up"]
        )
        return Response(PaymentSerializer(payment).data)


urlpatterns = [
    path("orders/<int:order_id>/payment/return/", PaymentReturnView.as_view()),
    path("payments/options/", OptionsView.as_view()),
    path("orders/<int:order_id>/payment/", PaymentView.as_view()),
    path("orders/<int:order_id>/payment/verify/", VerifyPaymentView.as_view()),
    path("orders/<int:order_id>/payment/poll/", PollPaymentView.as_view()),
]
