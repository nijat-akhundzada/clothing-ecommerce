from decimal import Decimal

from django.db import transaction

from apps.cart.services import (
    clear_locked_cart,
    get_or_create_cart,
    lock_cart,
    read_locked_items,
)
from apps.catalog.services import lock_sellable_variants
from apps.inventory.services import allocate_locked, lock_stocks, restore_locked
from common.errors import AppError

from .models import Order, OrderItem, OrderStatus, PaymentMethod

NEXT_STATUS = {
    OrderStatus.PENDING: OrderStatus.CONFIRMED,
    OrderStatus.CONFIRMED: OrderStatus.SHIPPED,
    OrderStatus.SHIPPED: OrderStatus.DELIVERED,
}
MAX_TOTAL = Decimal("99999999999999.99")


def checkout(
    user, recipient, *, payment_method=PaymentMethod.OFFLINE, checkout_key=None
):
    from apps.payments.services import create_payment, require_provider

    if payment_method not in PaymentMethod.values:
        raise AppError("validation_error", "Choose a supported payment method.", 400)
    if payment_method == PaymentMethod.UNITED_PAYMENT and checkout_key is None:
        raise AppError(
            "validation_error", "Online checkout requires a checkout key.", 400
        )
    get_or_create_cart(user)
    with transaction.atomic():
        cart = lock_cart(user)
        if checkout_key is not None:
            existing = Order.objects.filter(
                user=user, checkout_key=checkout_key
            ).first()
            if existing:
                if existing.payment_method != payment_method or any(
                    getattr(existing, field) != recipient[field]
                    for field in ("recipient_name", "phone", "address")
                ):
                    raise AppError(
                        "checkout_key_conflict",
                        "This key already belongs to another checkout request.",
                    )
                return existing
            if payment_method == PaymentMethod.OFFLINE:
                raise AppError(
                    "validation_error",
                    "Provide a checkout key for online payment only.",
                    400,
                )
        if payment_method == PaymentMethod.UNITED_PAYMENT:
            require_provider()
        quantities = dict(read_locked_items(cart))
        if not quantities:
            raise AppError("empty_cart", "Your cart is empty.")
        variants = lock_sellable_variants(quantities)
        stocks = lock_stocks(quantities)
        if any(stocks[pk].quantity < quantity for pk, quantity in quantities.items()):
            raise AppError("insufficient_stock", "One or more items are unavailable.")

        lines = []
        for pk, quantity in quantities.items():
            variant = variants[pk]
            lines.append(
                OrderItem(
                    variant_id=pk,
                    product_name=variant.product.name,
                    size=variant.size,
                    color=variant.color,
                    unit_price=variant.unit_price,
                    quantity=quantity,
                    line_total=variant.unit_price * quantity,
                )
            )
        total = sum((line.line_total for line in lines), Decimal("0"))
        if total > MAX_TOTAL:
            raise AppError(
                "total_out_of_range", "The order total exceeds the supported amount."
            )
        order = Order.objects.create(
            user=user,
            total=total,
            payment_method=payment_method,
            checkout_key=checkout_key,
            recipient_name=recipient["recipient_name"],
            phone=recipient["phone"],
            address=recipient["address"],
        )
        if payment_method == PaymentMethod.UNITED_PAYMENT:
            create_payment(order)
        for line in lines:
            line.order = order
        OrderItem.objects.bulk_create(lines)
        allocate_locked(stocks, quantities)
        clear_locked_cart(cart)
        return order


def can_fulfill(actor):
    return actor.is_active and actor.is_staff and actor.has_perm("orders.fulfill_order")


def _lock_order(order_id, owner=None):
    orders = Order.objects.select_for_update()
    if owner is not None:
        orders = orders.filter(user=owner)
    try:
        return orders.get(pk=order_id)
    except Order.DoesNotExist:
        raise AppError("not_found", "Order not found.", 404) from None


@transaction.atomic
def cancel_order(actor, order_id, *, customer_scope=True):
    from apps.payments.services import guard_cancellation

    if not customer_scope and not can_fulfill(actor):
        raise AppError("permission_denied", "You cannot manage orders.", 403)
    order = _lock_order(order_id, owner=actor if customer_scope else None)
    if order.status == OrderStatus.CANCELLED:
        return order
    eligible = order.status == OrderStatus.PENDING or (
        not customer_scope and order.status == OrderStatus.CONFIRMED
    )
    if not eligible:
        raise AppError("invalid_cancellation", "This order can no longer be cancelled.")
    guard_cancellation(order)
    return cancel_locked_order(order)


def cancel_locked_order(order):
    """Cancel an eligible locked order after the caller checks the payment state."""
    if order.status not in (OrderStatus.PENDING, OrderStatus.CONFIRMED):
        raise AppError("invalid_cancellation", "This order can no longer be cancelled.")
    quantities = dict(order.items.values_list("variant_id", "quantity"))
    restore_locked(lock_stocks(quantities), quantities)
    order.status = OrderStatus.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    return order


def confirm_paid_order(order):
    """Advance a locked online order after an approved payment is recorded."""
    from apps.payments.services import guard_fulfillment

    if (
        order.payment_method != PaymentMethod.UNITED_PAYMENT
        or order.status != OrderStatus.PENDING
    ):
        return False
    guard_fulfillment(order)
    order.status = OrderStatus.CONFIRMED
    order.save(update_fields=["status", "updated_at"])
    return True


@transaction.atomic
def transition_order(actor, order_id, target):
    from apps.payments.services import guard_fulfillment

    if not can_fulfill(actor):
        raise AppError("permission_denied", "You cannot manage orders.", 403)
    order = _lock_order(order_id)
    if target not in NEXT_STATUS.values() or NEXT_STATUS.get(order.status) != target:
        raise AppError("invalid_transition", "This status change is not allowed.")
    guard_fulfillment(order)
    order.status = target
    order.save(update_fields=["status", "updated_at"])
    return order


def list_customer_orders(user):
    return (
        Order.objects.filter(user=user)
        .select_related("payment")
        .prefetch_related("items")
        .order_by("-created_at", "-id")
    )
