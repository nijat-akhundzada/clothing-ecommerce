from django.conf import settings
from django.urls import path
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .configuration import https_origin
from .models import Payment, PaymentStatus
from .services import payment_for_order, reconcile_payment, start_payment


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

    class Meta:
        model = Payment
        fields = ("order_id", "status", "amount", "currency", "checkout_url")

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


urlpatterns = [
    path("payments/options/", OptionsView.as_view()),
    path("orders/<int:order_id>/payment/", PaymentView.as_view()),
    path("orders/<int:order_id>/payment/verify/", VerifyPaymentView.as_view()),
]
