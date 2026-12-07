from django.conf import settings
from django.db import IntegrityError, transaction

from common.errors import AppError

from .models import UNRESOLVED, UNSUCCESSFUL, Payment, PaymentStatus
from .provider import (
    CheckoutAuthenticationError,
    ProviderError,
    UnitedPayment,
    provider_amount,
)


def require_provider():
    config = settings.UNITED_PAYMENT
    if config is None:
        raise AppError("payment_disabled", "Online payment is unavailable.", 503)
    return config


def create_payment(order):
    config = require_provider()
    try:
        units = provider_amount(order.total, config.multiplier)
    except ValueError:
        raise AppError(
            "invalid_payment_amount", "This order cannot be paid online."
        ) from None
    return Payment.objects.create(
        order=order, amount=order.total, currency=order.currency, provider_units=units
    )


def payment_for_order(order_id, user=None):
    payments = Payment.objects.all()
    if user is not None:
        payments = payments.filter(order__user=user)
    try:
        return payments.get(order_id=order_id)
    except Payment.DoesNotExist:
        raise AppError("not_found", "Payment not found.", 404) from None


def _lock_rows(order_id):
    from apps.orders.models import Order

    order = Order.objects.select_for_update().get(pk=order_id)
    payment = Payment.objects.select_for_update().get(order=order)
    return order, payment


@transaction.atomic
def _claim_start(order_id):
    _, payment = _lock_rows(order_id)
    if payment.status != PaymentStatus.NEW:
        return payment, False
    payment.status = PaymentStatus.STARTING
    payment.save(update_fields=["status", "updated_at"])
    return payment, True


@transaction.atomic
def _save_start(order_id, result, *, failure_status=PaymentStatus.UNKNOWN):
    _, payment = _lock_rows(order_id)
    if payment.status not in UNRESOLVED:
        return payment
    if result is None:
        if payment.status == PaymentStatus.STARTING:
            payment.status = failure_status
            payment.save(update_fields=["status", "updated_at"])
        return payment
    tx_id, url = result
    if payment.transaction_id is not None and payment.transaction_id != tx_id:
        return payment
    payment.transaction_id = tx_id
    payment.checkout_url = url
    payment.status = PaymentStatus.PENDING
    payment.save(
        update_fields=["transaction_id", "checkout_url", "status", "updated_at"]
    )
    return payment


def start_payment(user, order_id):
    payment_for_order(order_id, user)
    provider = UnitedPayment(require_provider())
    payment, claimed = _claim_start(order_id)
    if not claimed:
        return payment
    try:
        result = provider.checkout(payment)
        return _save_start(order_id, result)
    except CheckoutAuthenticationError:
        _save_start(order_id, None, failure_status=PaymentStatus.NEW)
        raise AppError(
            "payment_provider_unavailable",
            "Could not connect to the payment provider. You can try opening checkout again.",
            503,
        ) from None
    except (ProviderError, IntegrityError):
        return _save_start(order_id, None)


@transaction.atomic
def _record_verification(order_id, result):
    from apps.orders.services import cancel_locked_order

    order, payment = _lock_rows(order_id)
    if payment.status not in UNRESOLVED:
        return payment
    tx_id, status, provider_status = result
    if payment.transaction_id is not None and payment.transaction_id != tx_id:
        return payment
    payment.transaction_id = tx_id
    payment.status = status
    payment.provider_status = provider_status
    if status in UNSUCCESSFUL:
        payment.checkout_url = ""
        cancel_locked_order(order)
    payment.save(
        update_fields=[
            "transaction_id",
            "status",
            "provider_status",
            "checkout_url",
            "updated_at",
        ]
    )
    return payment


def reconcile_payment(order_id, *, user=None):
    payment = payment_for_order(order_id, user)
    if payment.status not in UNRESOLVED:
        return payment
    provider = UnitedPayment(require_provider())
    try:
        result = provider.status(payment)
        return _record_verification(order_id, result)
    except (ProviderError, IntegrityError):
        return payment_for_order(order_id, user)


def guard_fulfillment(order):
    if (
        order.payment_method == "united_payment"
        and not Payment.objects.filter(
            order=order, status=PaymentStatus.APPROVED
        ).exists()
    ):
        raise AppError(
            "payment_required", "Verify payment before fulfilling this order."
        )


def guard_cancellation(order):
    if order.payment_method != "united_payment":
        return
    payment = Payment.objects.select_for_update().filter(order=order).first()
    if payment is None or payment.status != PaymentStatus.NEW:
        raise AppError(
            "payment_cancellation_blocked",
            "An online payment in progress or paid requires reconciliation.",
        )
    payment.status = PaymentStatus.CANCELLED
    payment.save(update_fields=["status", "updated_at"])
