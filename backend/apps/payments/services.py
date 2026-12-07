import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from common.errors import AppError

from .models import UNRESOLVED, UNSUCCESSFUL, Payment, PaymentStatus
from .provider import (
    CheckoutAuthenticationError,
    ProviderError,
    UnitedPayment,
    provider_amount,
)

logger = logging.getLogger("clothing.payments")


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
    payments = Payment.objects.select_related("order")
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
    payment.order = order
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
    provider = UnitedPayment(require_provider(), order_id=order_id)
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
    except IntegrityError:
        _log_storage_conflict("checkout", order_id)
        return _save_start(order_id, None)
    except ProviderError:
        return _save_start(order_id, None)


@transaction.atomic
def _record_verification(order_id, result, *, expected_transaction=None):
    from apps.orders.services import cancel_locked_order, confirm_paid_order

    order, payment = _lock_rows(order_id)
    if expected_transaction is not None and payment.transaction_id not in (
        None,
        expected_transaction,
    ):
        raise _return_mismatch()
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
    if status == PaymentStatus.APPROVED:
        confirm_paid_order(order)
    return payment


@transaction.atomic
def confirm_existing_approval(order_id):
    """Repair a stored, verified approval without contacting the gateway or altering stock."""
    from apps.orders.services import confirm_paid_order

    order, payment = _lock_rows(order_id)
    confirmed = payment.status == PaymentStatus.APPROVED and confirm_paid_order(order)
    return payment, confirmed


def reconcile_payment(order_id, *, user=None):
    return _reconcile(payment_for_order(order_id, user))


POLL_INTERVAL = timedelta(seconds=5)


def poll_payment(user, order_id):
    payment = payment_for_order(order_id, user)
    if payment.status not in UNRESOLVED:
        return _reconcile(payment)
    config = require_provider()
    now = timezone.now()
    # Reserve an in-flight window across workers. Authentication and status
    # each have a transport timeout and run outside database transactions.
    lease = now + POLL_INTERVAL + timedelta(seconds=2 * config.timeout)
    row = Payment.objects.filter(pk=payment.pk, status__in=UNRESOLVED)
    if not row.filter(Q(next_poll_at__isnull=True) | Q(next_poll_at__lte=now)).update(
        next_poll_at=lease
    ):
        return payment_for_order(order_id, user)
    try:
        return _reconcile(payment)
    finally:
        row.filter(next_poll_at=lease).update(next_poll_at=now + POLL_INTERVAL)


def reconcile_browser_return(user, order_id, encoded):
    from .returns import decode_return

    payment = payment_for_order(order_id, user)
    merchant_id, transaction_id = decode_return(encoded)
    if merchant_id != payment.merchant_id or (
        payment.transaction_id is not None and payment.transaction_id != transaction_id
    ):
        raise _return_mismatch()
    if payment.transaction_id is None and payment.status not in UNRESOLVED:
        raise _return_mismatch()
    return _reconcile(payment, expected_transaction=transaction_id)


def _return_mismatch():
    return AppError(
        "payment_return_mismatch", "Payment return does not match this order."
    )


def _reconcile(payment, *, expected_transaction=None):
    from apps.orders.models import OrderStatus

    order_id = payment.order_id
    if (
        payment.status == PaymentStatus.APPROVED
        and payment.order.status == OrderStatus.PENDING
    ):
        return confirm_existing_approval(order_id)[0]
    if payment.status not in UNRESOLVED:
        return payment
    provider = UnitedPayment(require_provider(), order_id=order_id)
    try:
        result = provider.status(payment)
        if expected_transaction is not None and result[0] != expected_transaction:
            raise _return_mismatch()
        return _record_verification(
            order_id, result, expected_transaction=expected_transaction
        )
    except IntegrityError:
        _log_storage_conflict("status", order_id)
        return payment_for_order(order_id)
    except ProviderError:
        return payment_for_order(order_id)


def _log_storage_conflict(operation, order_id):
    logger.warning(
        "Provider payment change not recorded",
        extra={
            "event": "payment_provider_rejected",
            "operation": operation,
            "order_id": order_id,
            "reason": "local_integrity_conflict",
        },
    )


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
