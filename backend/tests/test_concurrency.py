from queue import Queue
from threading import Barrier, Thread

import pytest
from django.contrib.auth.models import Permission
from django.db import close_old_connections, connection, connections

from apps.cart.models import Cart, CartItem
from apps.cart.services import set_item
from apps.inventory.models import Stock
from apps.inventory.services import adjust_stock
from apps.orders.models import Order, OrderItem, OrderStatus
from apps.orders.services import cancel_order, checkout, transition_order
from common.errors import AppError

pytestmark = pytest.mark.django_db(transaction=True)


def race(*operations):
    assert connection.vendor == "postgresql"
    assert connection.get_autocommit()
    barrier = Barrier(len(operations))
    results = Queue()

    def worker(operation):
        close_old_connections()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET lock_timeout = '5s'")
                cursor.execute("SET statement_timeout = '8s'")
                cursor.execute("SELECT pg_backend_pid()")
                pid = cursor.fetchone()[0]
            assert connection.get_autocommit()
            barrier.wait(timeout=6)
            try:
                value = operation()
            except AppError as exc:
                value = exc.code
            results.put((pid, value, None))
        except BaseException as exc:
            results.put((None, None, exc))
        finally:
            connections.close_all()

    threads = [
        Thread(target=worker, args=(operation,), daemon=True)
        for operation in operations
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=12)
        assert not thread.is_alive(), "Database worker did not complete."
    outcomes = [results.get_nowait() for _ in operations]
    for _, _, error in outcomes:
        if error:
            raise error
    assert len({pid for pid, _, _ in outcomes}) == len(operations)
    return [value for _, value, _ in outcomes]


def test_independent_customers_cannot_oversell(
    variants, customer, other_customer, recipient
):
    first, _ = variants
    set_item(customer, first.pk, 1)
    set_item(other_customer, first.pk, 1)
    outcomes = race(
        lambda: checkout(customer, recipient),
        lambda: checkout(other_customer, recipient),
    )
    (winner,) = [value for value in outcomes if isinstance(value, Order)]
    assert "insufficient_stock" in outcomes
    assert list(Order.objects.values_list("pk", flat=True)) == [winner.pk]
    assert OrderItem.objects.get().quantity == 1
    assert Stock.objects.get(variant=first).quantity == 0
    remaining = CartItem.objects.get()
    assert remaining.cart.user_id != winner.user_id and remaining.quantity == 1


def test_same_cart_can_only_checkout_once(variants, customer, recipient):
    first, _ = variants
    adjust_stock(first.pk, 1)
    set_item(customer, first.pk, 1)
    outcomes = race(
        lambda: checkout(customer, recipient), lambda: checkout(customer, recipient)
    )
    assert "empty_cart" in outcomes
    assert sum(isinstance(value, Order) for value in outcomes) == 1
    assert Order.objects.count() == Cart.objects.count() == 1
    assert OrderItem.objects.get().quantity == 1
    assert Stock.objects.get(variant=first).quantity == 1
    assert CartItem.objects.count() == 0


def test_concurrent_cancellation_restores_stock_once(variants, customer, recipient):
    first, second = variants
    adjust_stock(second.pk, 3)
    set_item(customer, first.pk, 1)
    set_item(customer, second.pk, 2)
    order = checkout(customer, recipient)
    outcomes = race(
        lambda: cancel_order(customer, order.pk),
        lambda: cancel_order(customer, order.pk),
    )
    assert [value.status for value in outcomes] == ["CANCELLED", "CANCELLED"]
    assert list(
        Stock.objects.order_by("variant_id").values_list("quantity", flat=True)
    ) == [1, 3]
    assert list(OrderItem.objects.values_list("quantity", flat=True)) == [1, 2]
    assert Order.objects.get().status == "CANCELLED"


def test_concurrent_stock_adjustments_use_current_quantity(variants):
    first, _ = variants
    outcomes = race(
        lambda: adjust_stock(first.pk, -1), lambda: adjust_stock(first.pk, -1)
    )
    assert "invalid_stock" in outcomes
    assert sum(isinstance(value, Stock) for value in outcomes) == 1
    assert Stock.objects.get(variant=first).quantity == 0
    outcomes = race(
        lambda: adjust_stock(first.pk, 2), lambda: adjust_stock(first.pk, 3)
    )
    assert all(isinstance(value, Stock) for value in outcomes)
    assert Stock.objects.get(variant=first).quantity == 5


def test_checkout_races_negative_staff_stock_adjustment(variants, customer, recipient):
    variant, _ = variants
    assert Stock.objects.get(variant=variant).quantity == 1
    set_item(customer, variant.pk, 1)
    cart = Cart.objects.get(user=customer)

    outcomes = race(
        lambda: checkout(customer, recipient),
        lambda: adjust_stock(variant.pk, -1),
    )

    assert Stock.objects.get(variant=variant).quantity == 0
    assert Cart.objects.get(user=customer).pk == cart.pk
    (winner,) = [result for result in outcomes if isinstance(result, (Order, Stock))]
    if isinstance(winner, Order):
        assert "invalid_stock" in outcomes
        order = Order.objects.get()
        assert (order.pk, order.user_id, order.status) == (
            winner.pk,
            customer.pk,
            OrderStatus.PENDING,
        )
        line = OrderItem.objects.get(order=order)
        assert (line.variant_id, line.quantity) == (variant.pk, 1)
        assert not cart.items.exists()
    else:
        assert "insufficient_stock" in outcomes
        assert not Order.objects.exists()
        assert not OrderItem.objects.exists()
        assert list(cart.items.values_list("variant_id", "quantity")) == [
            (variant.pk, 1)
        ]


def test_staff_shipping_races_staff_cancellation(
    variants, customer, django_user_model, recipient
):
    variant, _ = variants
    fulfill = Permission.objects.get(
        content_type__app_label="orders", codename="fulfill_order"
    )
    shipper = django_user_model.objects.create_user(username="shipper", is_staff=True)
    canceller = django_user_model.objects.create_user(
        username="canceller", is_staff=True
    )
    shipper.user_permissions.add(fulfill)
    canceller.user_permissions.add(fulfill)
    set_item(customer, variant.pk, 1)
    confirmed = transition_order(
        shipper, checkout(customer, recipient).pk, OrderStatus.CONFIRMED
    )
    assert confirmed.status == OrderStatus.CONFIRMED
    assert Stock.objects.get(variant=variant).quantity == 0

    outcomes = race(
        lambda: transition_order(shipper, confirmed.pk, OrderStatus.SHIPPED),
        lambda: cancel_order(canceller, confirmed.pk, customer_scope=False),
    )

    (winner,) = [result for result in outcomes if isinstance(result, Order)]
    order = Order.objects.get()
    assert (order.pk, order.status) == (confirmed.pk, winner.status)
    line = OrderItem.objects.get(order=order)
    assert (line.variant_id, line.quantity) == (variant.pk, 1)
    assert not CartItem.objects.filter(cart__user=customer).exists()
    stock = Stock.objects.get(variant=variant)
    if order.status == OrderStatus.SHIPPED:
        assert "invalid_cancellation" in outcomes
        assert stock.quantity == 0
    else:
        assert order.status == OrderStatus.CANCELLED
        assert "invalid_transition" in outcomes
        assert stock.quantity == 1
